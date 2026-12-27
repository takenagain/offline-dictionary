use axum::{Router, body::{Body, to_bytes}, extract::connect_info::MockConnectInfo, http::{Request, StatusCode}};
use std::{fs, net::SocketAddr, path::PathBuf};
use tower::ServiceExt;

fn pack(name: &str) -> PathBuf {
    let folder = std::env::temp_dir().join(format!("phrase-http-{}-{name}", std::process::id()));
    fs::create_dir(&folder).unwrap();
    let sentences: String = (0..80).map(|i| format!("{i}\teng\tPlease enjoy your time off, number {i}.\tann\t\\N\t\\N\n")).collect();
    for (file, bytes) in phrase_build::build_tatoeba(&sentences, "eng\t5\tann\t\n", "2026-12-26", 500).unwrap().files {
        fs::write(folder.join(file), bytes).unwrap();
    }
    folder
}

fn from(router: &Router, address: &str) -> Router {
    router.clone().layer(MockConnectInfo(address.parse::<SocketAddr>().unwrap()))
}

async fn get(router: &Router, uri: &str) -> (StatusCode, Option<String>, serde_json::Value) {
    let response = router.clone().oneshot(Request::get(uri).body(Body::empty()).unwrap()).await.unwrap();
    let retry = response.headers().get("retry-after").map(|v| v.to_str().unwrap().to_string());
    let (status, body) = (response.status(), to_bytes(response.into_body(), 1 << 20).await.unwrap());
    (status, retry, serde_json::from_slice(&body).unwrap_or_default())
}

#[tokio::test]
async fn answers_with_bounded_pages_and_refuses_bad_questions() {
    let folder = pack("answers");
    let router = from(&phrase_http::service(&[folder.clone()], false).unwrap(), "192.0.2.1:1000");
    let (status, _, body) = get(&router, "/v1/search?q=enjoy%20your%20*").await;
    assert_eq!(status, StatusCode::OK);
    assert_eq!((body["total"].as_u64(), body["hits"].as_array().unwrap().len()), (Some(80), 10));
    assert_eq!(body["credit"]["license"], "CC BY 2.0 FR");
    assert_eq!(body["hits"][0]["author"], "ann");
    let (_, _, body) = get(&router, "/v1/search?q=time+off&limit=100000&offset=5").await;
    assert_eq!(body["hits"].as_array().unwrap().len(), 50);

    let long = format!("/v1/search?q={}", "a".repeat(201));
    for uri in ["/v1/search", "/v1/search?q=", "/v1/search?q=*", "/v1/search?q=a&limit=-1", "/v1/search?q=a&offset=x", &long] {
        let (status, _, body) = get(&router, uri).await;
        assert_eq!(status, StatusCode::BAD_REQUEST, "{uri}");
        assert!(body["error"].is_string(), "{uri}");
    }
    assert_eq!(get(&router, "/health").await.0, StatusCode::OK);
    fs::remove_dir_all(folder).unwrap();
}

#[tokio::test]
async fn limits_each_client_on_its_own() {
    let folder = pack("limits");
    let service = phrase_http::service(&[folder.clone()], false).unwrap();
    let (one, two) = (from(&service, "192.0.2.1:1000"), from(&service, "192.0.2.2:1000"));
    let mut refused = None;
    for _ in 0..60 {
        let (status, retry, _) = get(&one, "/v1/search?q=time").await;
        if status == StatusCode::TOO_MANY_REQUESTS {
            refused = retry;
            break;
        }
    }
    assert_eq!(refused.as_deref(), Some("1"));
    assert_eq!(get(&two, "/v1/search?q=time").await.0, StatusCode::OK);
    fs::remove_dir_all(folder).unwrap();
}

#[tokio::test(flavor = "multi_thread")]
async fn turns_requests_away_when_too_many_wait() {
    let folder = pack("busy");
    let service = phrase_http::service(&[folder.clone()], false).unwrap();
    // Every request comes from another client, so only the queue can refuse it.
    let requests: Vec<_> = (0..250)
        .map(|i| {
            let router = from(&service, &format!("192.0.2.{i}:1000"));
            tokio::spawn(async move { get(&router, "/v1/search?q=enjoy+your+time+off&limit=50").await })
        })
        .collect();
    let mut answers = vec![];
    for request in requests {
        answers.push(request.await.unwrap());
    }
    assert!(answers.iter().all(|(status, ..)| matches!(*status, StatusCode::OK | StatusCode::SERVICE_UNAVAILABLE)));
    assert!(answers.iter().filter(|(status, ..)| *status == StatusCode::OK).count() >= 33);
    // All permits and engines came back.
    let router = from(&service, "198.51.100.1:1000");
    for _ in 0..20 {
        assert_eq!(get(&router, "/v1/search?q=time").await.0, StatusCode::OK);
    }
    fs::remove_dir_all(folder).unwrap();
}

#[tokio::test]
async fn does_not_start_with_a_damaged_pack() {
    let folder = pack("damaged");
    let block = fs::read(folder.join("s0.bin")).unwrap();
    fs::write(folder.join("s0.bin"), &block[..block.len() - 1]).unwrap();
    assert!(phrase_http::service(&[folder.clone()], false).is_err());
    fs::remove_file(folder.join("s0.bin")).unwrap();
    assert!(phrase_http::service(&[folder.clone()], false).is_err());
    fs::remove_dir_all(folder).unwrap();
}

#[tokio::test]
async fn serves_several_packs_and_each_request_uses_one() {
    let first = pack("first");
    let second = std::env::temp_dir().join(format!("phrase-http-{}-second", std::process::id()));
    fs::create_dir(&second).unwrap();
    let posts = "7\tMay I take time off before the project ends?\tCat\t70\tCC BY-SA 3.0\n";
    for (file, bytes) in phrase_build::build_workplace(posts, &[].into(), "2024-04-06", 500).unwrap().files {
        fs::write(second.join(file), bytes).unwrap();
    }
    let router = from(&phrase_http::service(&[first.clone(), second.clone()], false).unwrap(), "192.0.2.1:1000");
    for uri in ["/v1/search?q=time+off", "/v1/search?q=time+off&pack=tatoeba-en"] {
        let (_, _, body) = get(&router, uri).await;
        assert_eq!(body["total"], 80);
        // These have one licence for the whole pack and no author pages.
        assert!(body["hits"][0].get("profile").is_none() && body["hits"][0].get("license").is_none());
    }
    let (_, _, body) = get(&router, "/v1/search?q=time+off&pack=workplace-se").await;
    assert_eq!((&body["total"], &body["hits"][0]["license"]), (&1.into(), &"CC BY-SA 3.0".into()));
    assert_eq!(body["hits"][0]["profile"], "https://workplace.stackexchange.com/users/70");
    let (status, _, body) = get(&router, "/v1/search?q=time+off&pack=other").await;
    assert_eq!((status, &body["error"]), (StatusCode::BAD_REQUEST, &"There is no such pack. Use tatoeba-en or workplace-se.".into()));

    assert!(phrase_http::service(&[first.clone(), first.clone()], false).is_err());
    assert!(phrase_http::service(&[], false).is_err());
    fs::remove_dir_all(first).unwrap();
    fs::remove_dir_all(second).unwrap();
}
