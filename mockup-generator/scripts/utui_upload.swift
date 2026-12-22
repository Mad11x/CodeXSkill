import AppKit
import WebKit
import Foundation

// macOS 14+. One authorized final image per invocation. stdout contains only a verified URL.
func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}
let page = URL(string:"https://s.utui.cc/create_sc.php")!
let bucket = "https://s3.us-west-2.amazonaws.com/s.utui.cc"
typealias JSON = [String:Any]
struct Upload {
    let url: URL
    let view: String
    let fields: [String:String]
    init?(_ result: JSON) {
        guard let items = result["urls"] as? [JSON], items.count == 1,
              (result["errors"] as? [Any] ?? []).isEmpty,
              let item = items.first, item["index"] as? Int == 0,
              let target = item["upload"] as? JSON,
              let raw = target["url"] as? String, raw == bucket || raw == bucket+"/",
              let endpoint = URL(string:raw),
              let params = target["fields"] as? [String:String], !params.isEmpty,
              params.keys.allSatisfy({ $0.range(of:"^[A-Za-z0-9_.-]+$", options:.regularExpression) != nil && $0.lowercased() != "file" }),
              let address = item["view_url"] as? String,
              address.range(of:"^https://s[.]utui[.]cc/u/[A-Za-z0-9_./-]+$",options:.regularExpression) != nil,
              !address.contains(".."), !address.hasSuffix("/") else { return nil }
        url = endpoint
        fields = params
        view = address
    }
    func request(_ bytes: Data, _ mime: String) -> URLRequest {
        let boundary = "utui-" + UUID().uuidString
        var body = Data()
        func add(_ value: String) { body.append(Data(value.utf8)) }
        for (name,value) in fields.sorted(by:{$0.key<$1.key}) {
            add("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(name)\"\r\n\r\n\(value)\r\n")
        }
        let ext = mime == "image/jpeg" ? "jpg" : "png"
        add("--\(boundary)\r\nContent-Disposition: form-data; name=\"file\"; filename=\"mockup.\(ext)\"\r\nContent-Type: \(mime)\r\n\r\n")
        body.append(bytes)
        add("\r\n--\(boundary)--\r\n")
        var req = URLRequest(url:url,timeoutInterval:90)
        req.httpMethod = "POST"
        req.setValue("multipart/form-data; boundary=\(boundary)",forHTTPHeaderField:"Content-Type")
        req.httpBody = body
        return req
    }
}

final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest, completionHandler: @escaping @Sendable (URLRequest?) -> Void) { completionHandler(nil) }
}

let signJS = """
if (location.origin !== "https://s.utui.cc" || location.pathname !== "/create_sc.php") return {status:401};
const response = await fetch("/get_upload_url", {
 method:"POST", headers:{"Content-Type":"application/json"},
 body:JSON.stringify([{index:0, size:size, type:mime, file:{}}]),
 credentials:"same-origin", redirect:"manual", cache:"no-store"
});
if (response.type === "opaqueredirect") return {status:401};
if (!response.ok) return {status:response.status};
if (!(response.headers.get("Content-Type")||"").includes("json")) {
 const text=await response.text();
 try {return {status:200,result:JSON.parse(text)}} catch {return {status:401}}
}
return {status:200,result:await response.json()};
"""

@MainActor final class Client: NSObject, WKNavigationDelegate, NSWindowDelegate {
    let bytes: Data
    let mime: String
    let web: WKWebView
    let window: NSWindow
    var signing = false
    var retry = false
    var uploading = false
    init(_ data: Data, _ type: String) {
        bytes=data
        mime=type
        let config = WKWebViewConfiguration()
        // Dedicated first-party WebKit session. Login data never goes through the CLI.
        config.websiteDataStore=WKWebsiteDataStore(forIdentifier:UUID(uuidString:"75747569-C5D2-4A50-98A1-2DC3F62EE6DB")!)
        web=WKWebView(frame:NSRect(x:0,y:0,width:800,height:720),configuration:config)
        window=NSWindow(contentRect:web.frame,styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
        super.init()
        window.isReleasedWhenClosed=false
        window.delegate=self
        window.contentView=web
        window.center()
        web.navigationDelegate=self
    }
    func begin() {
        DispatchQueue.main.asyncAfter(deadline:.now()+600) { fail("TIMEOUT: check upload state before retrying.") }
        web.load(URLRequest(url:page,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:30))
    }
    func windowWillClose(_ notification: Notification) { fail("LOGIN_CANCELLED") }
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
        if action.targetFrame?.isMainFrame == true {
            guard let url=action.request.url, url.scheme=="https", let host=url.host,
                  ["s.utui.cc","auth.successfulmatch.com"].contains(host), url.port == nil || url.port == 443
            else { decisionHandler(.cancel); fail("Unexpected sign-in destination. Stopped.") }
            window.title="图床登录 · https://" + host
            if host != "s.utui.cc" || url.path.hasPrefix("/auth/login") {
                if !window.isVisible {
                    FileHandle.standardError.write(Data("LOGIN_REQUIRED: 请在图床登录窗口完成公司账号登录。\n".utf8))
                    NSApp.setActivationPolicy(.regular)
                    window.makeKeyAndOrderFront(nil)
                    NSApp.activate(ignoringOtherApps:true)
                }
            }
        }
        decisionHandler(.allow)
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { fail("Cannot open team login page.") }
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { fail("Team page failed to load.") }
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard webView.url?.host == page.host, webView.url?.path == page.path, !signing, !uploading else { return }
        signing=true
        window.orderOut(nil)
        web.callAsyncJavaScript(signJS,arguments:["size":bytes.count,"mime":mime],in:nil,in:.defaultClient) { [self] response in
            guard case .success(let value) = response, let reply=value as? JSON, let status=reply["status"] as? Int else {fail("Signing request failed. No S3 upload.")}
            if status == 401 && !retry {
                retry=true
                signing=false
                web.load(URLRequest(url:page,cachePolicy:.reloadIgnoringLocalCacheData))
                return
            }
            guard status==200 else {fail("Signing HTTP \(status). No S3 upload.")}
            guard let info=reply["result"] as? JSON, let upload=Upload(info) else {fail("Invalid signing response. No S3 upload.")}
            uploading=true
            let config=URLSessionConfiguration.ephemeral
            config.httpShouldSetCookies=false
            config.httpCookieStorage=nil
            config.urlCredentialStorage=nil
            let session=URLSession(configuration:config,delegate:NoRedirect(),delegateQueue:nil)
            let req=upload.request(bytes,mime)
            let view=upload.view
            session.dataTask(with:req) { _, response, error in
                guard error==nil, let http=response as? HTTPURLResponse else {fail("S3 result unknown. Do not resubmit automatically.")}
                guard (200...299).contains(http.statusCode) else {fail("S3 upload failed: HTTP \(http.statusCode).")}
                print(view)
                exit(0)
            }.resume()
        }
    }
}

guard CommandLine.arguments.count == 2 else {fail("Usage: utui_upload <final.png|final.jpg>")}
let file=URL(fileURLWithPath:CommandLine.arguments[1])
guard let bytes=try? Data(contentsOf:file,options:.mappedIfSafe), !bytes.isEmpty, bytes.count<=104857600 else {fail("Missing or oversized image. Limit 100 MiB.")}
let mime: String
if bytes.starts(with:[137,80,78,71,13,10,26,10]) {mime="image/png"}
else if bytes.starts(with:[255,216,255]) {mime="image/jpeg"}
else {fail("Use a PNG or JPEG image.")}
MainActor.assumeIsolated {
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
let client=Client(bytes,mime)
client.begin()
withExtendedLifetime(client) { app.run() }
}
