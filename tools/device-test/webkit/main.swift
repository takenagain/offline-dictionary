// Runs the built plugin in WKWebView, the engine of Obsidian on iPhone and iPad, without a device.
//
//   swiftc -O tools/device-test/webkit/main.swift -o dist/webkit-test
//   dist/webkit-test tools/device-test/webkit/page.html "dist/device-test/Phrase test vault" [lockdown]
//
// "lockdown" turns on WebKit's Lockdown Mode for the page, which removes WebAssembly.
// Exits with 0 when every check passed.
import WebKit

let arguments = CommandLine.arguments
let page = URL(fileURLWithPath: arguments[1])
let vault = URL(fileURLWithPath: arguments[2], isDirectory: true)

final class Host: NSObject, WKURLSchemeHandler, WKScriptMessageHandlerWithReply, WKNavigationDelegate {
  // Only the page itself is served. A request for anything else fails, so the plugin has no network here.
  func webView(_ view: WKWebView, start task: WKURLSchemeTask) {
    let url = task.request.url!
    guard url.path == "/page.html", let data = try? Data(contentsOf: page) else {
      print("- refused request: \(url)")
      task.didFailWithError(URLError(.fileDoesNotExist))
      return
    }
    task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": "text/html"])!)
    task.didReceive(data)
    task.didFinish()
  }
  func webView(_ view: WKWebView, stop task: WKURLSchemeTask) {}

  // Files cross the native bridge as base64, as in Obsidian's mobile file adapter.
  func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage, replyHandler reply: @escaping (Any?, String?) -> Void) {
    let request = message.body as! [String: String]
    let path = vault.appendingPathComponent(request["path"]!)
    DispatchQueue.global().async {
      var answer: Any?
      if request["do"] == "read" {
        answer = (try? Data(contentsOf: path))?.base64EncodedString()
      } else if let names = try? FileManager.default.contentsOfDirectory(atPath: path.path) {
        answer = names.map { name -> [Any] in
          var folder: ObjCBool = false
          FileManager.default.fileExists(atPath: path.appendingPathComponent(name).path, isDirectory: &folder)
          return [name, folder.boolValue]
        }
      }
      DispatchQueue.main.async { reply(answer, answer == nil ? "missing \(request["path"]!)" : nil) }
    }
  }

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    view.callAsyncJavaScript("return await window.test()", arguments: [:], in: nil, in: .page) { result in
      switch result {
      case .success(let report):
        let text = report as? String ?? "no report"
        print(text)
        exit(text.contains("FAIL") ? 1 : 0)
      case .failure(let error):
        print("FAIL: \(error)")
        exit(1)
      }
    }
  }
}

let host = Host()
let configuration = WKWebViewConfiguration()
configuration.setURLSchemeHandler(host, forURLScheme: "capacitor")
configuration.userContentController.addScriptMessageHandler(host, contentWorld: .page, name: "files")
configuration.defaultWebpagePreferences.isLockdownModeEnabled = arguments.count > 3 && arguments[3] == "lockdown"
let application = NSApplication.shared
application.setActivationPolicy(.prohibited)
let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 390, height: 844), configuration: configuration)
view.navigationDelegate = host
view.load(URLRequest(url: URL(string: "capacitor://localhost/page.html")!))
DispatchQueue.main.asyncAfter(deadline: .now() + 60) {
  print("FAIL: no answer within a minute")
  exit(1)
}
application.run()
