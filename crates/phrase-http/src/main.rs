//! phrase-http <pack folder>... [--listen 127.0.0.1:8973] [--behind-proxy]

use std::{env, net::SocketAddr, path::PathBuf, process::ExitCode};

const USAGE: &str = "usage: phrase-http <pack folder>... [--listen 127.0.0.1:8973] [--behind-proxy]";

async fn run() -> Result<(), String> {
    let mut args = env::args().skip(1);
    let (mut folders, mut listen, mut behind_proxy) = (vec![], "127.0.0.1:8973".to_string(), false);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--listen" => listen = args.next().ok_or(USAGE)?,
            "--behind-proxy" => behind_proxy = true,
            _ if arg.starts_with('-') => return Err(USAGE.into()),
            _ => folders.push(PathBuf::from(arg)),
        }
    }
    if folders.is_empty() {
        return Err(USAGE.into());
    }
    let service = phrase_http::service(&folders, behind_proxy)?;
    let listener = tokio::net::TcpListener::bind(&listen).await.map_err(|e| format!("{listen}: {e}"))?;
    println!("serving {} on http://{}", folders.iter().map(|f| f.to_string_lossy()).collect::<Vec<_>>().join(" and "), listener.local_addr().map_err(|e| e.to_string())?);
    axum::serve(listener, service.into_make_service_with_connect_info::<SocketAddr>()).await.map_err(|e| e.to_string())
}

#[tokio::main]
async fn main() -> ExitCode {
    match run().await {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            ExitCode::FAILURE
        }
    }
}
