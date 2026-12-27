//! `GET /v1/search?q=&limit=&offset=` and `GET /health` over one phrase pack.

use axum::{
    Json, Router,
    extract::{ConnectInfo, Query, State, rejection::QueryRejection},
    http::{HeaderMap, HeaderValue, StatusCode, header::RETRY_AFTER},
    response::{IntoResponse, Response},
    routing::get,
};
use governor::{DefaultKeyedRateLimiter, Quota, RateLimiter, clock::{Clock, DefaultClock}};
use phrase_core::{Engine, Error, Step};
use std::{
    net::{IpAddr, Ipv6Addr, SocketAddr},
    num::NonZeroU32,
    path::{Path, PathBuf},
    sync::{Arc, Mutex, PoisonError},
};
use tokio::sync::Semaphore;

/// Searches that run at the same time. Each has its own engine.
const MAX_SEARCHES: usize = 4;
/// Requests that may wait for an engine. The next one is turned away.
const MAX_WAITING: usize = 32;
/// Unpacked blocks that each engine keeps between searches.
const CACHE_BYTES: usize = 32 << 20;
/// For one client: a steady rate, and how many requests may come at once.
const PER_SECOND: NonZeroU32 = NonZeroU32::new(10).unwrap();
const BURST: NonZeroU32 = NonZeroU32::new(30).unwrap();
/// Clients to remember before those that were quiet are forgotten.
const MAX_CLIENTS: usize = 10_000;

struct Service {
    folder: PathBuf,
    engines: Mutex<Vec<Engine>>,
    /// One permit for each engine.
    free: Arc<Semaphore>,
    /// One permit for each request that runs or waits.
    admitted: Arc<Semaphore>,
    clients: DefaultKeyedRateLimiter<IpAddr>,
    behind_proxy: bool,
}

/// Checks the whole pack, then makes the service. With `behind_proxy`, a client is the last address in
/// `X-Forwarded-For`, which is the one that the proxy itself wrote. Without a proxy anybody can write that header.
pub fn service(folder: &Path, behind_proxy: bool) -> Result<Router, String> {
    let manifest = read(folder, "manifest.json").map_err(|e| e.to_string())?;
    let open = || Engine::open(&manifest, CACHE_BYTES).map_err(|e| e.to_string());
    let engine = open()?;
    for name in engine.manifest().blocks.keys() {
        read(folder, name).and_then(|stored| engine.check(name, &stored)).map_err(|e| e.to_string())?;
    }
    let count = std::thread::available_parallelism().map_or(1, |n| n.get()).min(MAX_SEARCHES);
    let engines = (0..count).map(|_| open()).collect::<Result<_, _>>()?;
    let service = Service {
        folder: folder.into(),
        engines: Mutex::new(engines),
        free: Arc::new(Semaphore::new(count)),
        admitted: Arc::new(Semaphore::new(count + MAX_WAITING)),
        clients: RateLimiter::keyed(Quota::per_second(PER_SECOND).allow_burst(BURST)),
        behind_proxy,
    };
    Ok(Router::new().route("/v1/search", get(search)).route("/health", get(|| async { "ok" })).with_state(Arc::new(service)))
}

#[derive(serde::Deserialize)]
struct Ask {
    q: String,
    #[serde(default = "ten")]
    limit: usize,
    #[serde(default)]
    offset: usize,
}

fn ten() -> usize {
    10
}

async fn search(
    State(service): State<Arc<Service>>,
    ConnectInfo(peer): ConnectInfo<SocketAddr>,
    headers: HeaderMap,
    ask: Result<Query<Ask>, QueryRejection>,
) -> Response {
    let client = client(peer.ip(), service.behind_proxy.then_some(&headers));
    if let Err(seconds) = service.allow(client) {
        return refuse(StatusCode::TOO_MANY_REQUESTS, "Too many requests.", Some(seconds));
    }
    let Ok(Query(ask)) = ask else {
        return refuse(StatusCode::BAD_REQUEST, "Use ?q=<phrase>, with whole numbers for limit and offset.", None);
    };
    let busy = || refuse(StatusCode::SERVICE_UNAVAILABLE, "Too many searches are running.", Some(1));
    let Ok(admitted) = service.admitted.clone().try_acquire_owned() else { return busy() };
    let Ok(free) = service.free.clone().acquire_owned().await else { return busy() };
    // The permits go into the task: it runs to its end even when the client has gone.
    let answer = tokio::task::spawn_blocking(move || {
        let _permits = (admitted, free);
        service.answer(&ask)
    });
    match answer.await {
        Ok(Ok(step)) => Json(step).into_response(),
        Ok(Err(Error::Query(message))) => refuse(StatusCode::BAD_REQUEST, &message, None),
        Ok(Err(Error::Pack(message))) => {
            eprintln!("search failed: {message}");
            refuse(StatusCode::INTERNAL_SERVER_ERROR, "The search failed.", None)
        }
        Err(e) => {
            eprintln!("search stopped: {e}");
            refuse(StatusCode::INTERNAL_SERVER_ERROR, "The search failed.", None)
        }
    }
}

impl Service {
    fn allow(&self, client: IpAddr) -> Result<(), u64> {
        if self.clients.len() > MAX_CLIENTS {
            self.clients.retain_recent();
        }
        self.clients.check_key(&client).map_err(|e| e.wait_time_from(DefaultClock::default().now()).as_secs() + 1)
    }

    fn answer(&self, ask: &Ask) -> Result<Step, Error> {
        let engines = || self.engines.lock().unwrap_or_else(PoisonError::into_inner);
        let mut engine = engines().pop().ok_or_else(|| Error::Pack("no engine is free".into()))?;
        let step = run(&mut engine, &self.folder, ask);
        engines().push(engine);
        step
    }
}

fn run(engine: &mut Engine, folder: &Path, ask: &Ask) -> Result<Step, Error> {
    loop {
        match engine.search(&ask.q, ask.limit, ask.offset)? {
            Step::Need { need } => {
                for name in need {
                    engine.put(&name, &read(folder, &name)?)?;
                }
            }
            done => return Ok(done),
        }
    }
}

fn read(folder: &Path, name: &str) -> Result<Vec<u8>, Error> {
    std::fs::read(folder.join(name)).map_err(|e| Error::Pack(format!("{name}: {e}")))
}

/// One home or office usually has a whole /64 of IPv6 addresses, so that is one client.
fn client(peer: IpAddr, proxy_headers: Option<&HeaderMap>) -> IpAddr {
    let forwarded = proxy_headers
        .and_then(|h| h.get_all("x-forwarded-for").iter().next_back())
        .and_then(|v| v.to_str().ok()?.rsplit(',').next()?.trim().parse().ok());
    match forwarded.unwrap_or(peer).to_canonical() {
        IpAddr::V6(ip) => IpAddr::V6(Ipv6Addr::from_bits(ip.to_bits() >> 64 << 64)),
        ip => ip,
    }
}

fn refuse(status: StatusCode, message: &str, retry_after: Option<u64>) -> Response {
    let mut response = (status, Json(serde_json::json!({ "error": message }))).into_response();
    if let Some(seconds) = retry_after {
        response.headers_mut().insert(RETRY_AFTER, HeaderValue::from(seconds));
    }
    response
}

#[cfg(test)]
mod tests {
    use super::*;

    fn headers(values: &[&'static str]) -> HeaderMap {
        values.iter().map(|v| ("x-forwarded-for".parse().unwrap(), HeaderValue::from_static(v))).collect()
    }

    #[test]
    fn a_client_is_the_peer_unless_a_proxy_is_trusted() {
        let peer: IpAddr = "192.0.2.1".parse().unwrap();
        assert_eq!(client(peer, None), peer);
        assert_eq!(client(peer, Some(&headers(&["203.0.113.9, 198.51.100.7"]))).to_string(), "198.51.100.7");
        assert_eq!(client(peer, Some(&headers(&["203.0.113.9", "198.51.100.8"]))).to_string(), "198.51.100.8");
        assert_eq!(client(peer, Some(&headers(&["nonsense"]))), peer);
        assert_eq!(client(peer, Some(&headers(&[]))), peer);
    }

    #[test]
    fn a_client_with_ipv6_is_its_network() {
        assert_eq!(client("2001:db8:1:2:3:4:5:6".parse().unwrap(), None).to_string(), "2001:db8:1:2::");
        assert_eq!(client("::ffff:192.0.2.1".parse().unwrap(), None).to_string(), "192.0.2.1");
    }
}
