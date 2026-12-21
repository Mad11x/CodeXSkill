// macOS 14+. Compile beside rt_work_item.js in a private directory.
// --check performs only GET requests. --create requires a JSON file.
import AppKit
import WebKit
import Foundation

func stop(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

let args = CommandLine.arguments
let create = args.count == 3 && args[1] == "--create"
guard create || (args.count == 2 && args[1] == "--check") else {
    stop("Usage: rt_work_item --check | --create request.json")
}
let folder = URL(fileURLWithPath: args[0]).deletingLastPathComponent()
guard let client = try? String(contentsOf: folder.appendingPathComponent("rt_work_item.js"), encoding: .utf8) else {
    stop("Missing rt_work_item.js beside executable.")
}
let request = create ? (try? Data(contentsOf: URL(fileURLWithPath: args[2]))) : Data("{}".utf8)
guard let request, let input = try? JSONSerialization.jsonObject(with: request) as? [String:String] else {
    stop("Invalid RT request file.")
}
let home = URL(string: "https://rt.utui.cc/")!

@MainActor final class RTSession: NSObject, WKNavigationDelegate, NSWindowDelegate {
    let view: WKWebView
    let window: NSWindow
    var busy = false
    var login = false
    var sending = false
    let client: String
    let input: [String:String]
    init(client: String, input: [String:String]) {
        self.client = client
        self.input = input
        let config = WKWebViewConfiguration()
        // Use the same dedicated company SSO session as the image uploader.
        config.websiteDataStore = WKWebsiteDataStore(forIdentifier: UUID(uuidString: "75747569-C5D2-4A50-98A1-2DC3F62EE6DB")!)
        view = WKWebView(frame: NSRect(x:0,y:0,width:950,height:740), configuration: config)
        window = NSWindow(contentRect:view.frame, styleMask:[.titled,.closable,.resizable], backing:.buffered, defer:false)
        super.init()
        window.isReleasedWhenClosed = false
        window.contentView = view
        window.center()
        window.delegate = self
        view.navigationDelegate = self
    }
    func start() {
        DispatchQueue.main.asyncAfter(deadline:.now()+600) { self.abort("RT timeout.") }
        view.load(URLRequest(url:home, cachePolicy:.reloadIgnoringLocalCacheData, timeoutInterval:60))
    }
    func abort(_ reason:String) -> Never {
        stop(reason + (sending ? " Creation status unknown. Check DE4 before retrying." : " No work item posted."))
    }
    func showLogin() {
        guard !login else { return }
        login = true
        FileHandle.standardError.write(Data("LOGIN_REQUIRED: 请在 RT 登录窗口选择 Continue with Keycloak 并完成登录。\n".utf8))
        NSApp.setActivationPolicy(.regular)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        poll()
    }
    func poll() {
        DispatchQueue.main.asyncAfter(deadline:.now()+3) {
            guard self.login && !self.sending else { return }
            if !self.view.isLoading && !self.busy && self.view.url?.host == home.host { self.probe() }
            self.poll()
        }
    }
    func windowWillClose(_ notification:Notification) { abort("RT login cancelled.") }
    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction, decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        if action.targetFrame?.isMainFrame == true {
            guard let url = action.request.url, let host = url.host, url.scheme == "https",
                  url.port == nil || url.port == 443, [home.host, "auth.successfulmatch.com"].contains(host) else {
                decisionHandler(.cancel)
                abort("Unexpected RT sign-in destination.")
            }
            window.title = "RT 登录 · https://" + host
            if host != home.host { showLogin() }
        }
        decisionHandler(.allow)
    }
    func webView(_ webView:WKWebView, didFailProvisionalNavigation navigation:WKNavigation!, withError error:Error) {
        if (error as NSError).code != NSURLErrorCancelled { abort("RT navigation failed.") }
    }
    func webView(_ webView:WKWebView, didFinish navigation:WKNavigation!) {
        if !busy && !sending && view.url?.host == home.host { probe() }
    }
    func probe() {
        busy = true
        let source = """
        if (location.origin !== "https://rt.utui.cc") return 401
        const res = await fetch("/api/v2/users/me/workspaces/?paginate=offset&offset=0&per_page=100&count=false", {
            headers:{Accept:"application/vnd.rt.v2+json"}, cache:"no-store", credentials:"same-origin", redirect:"manual"
        })
        return res.type === "opaqueredirect" || (res.ok && !res.headers.get("Content-Type")?.includes("json")) ? 401 : res.status
        """
        view.callAsyncJavaScript(source, arguments:[:], in:nil, in:.defaultClient) { [self] result in
            busy = false
            guard case .success(let value) = result, let status = value as? Int else {
                if view.isLoading || login { return }
                abort("RT session check failed.")
            }
            if status == 401 { showLogin(); return }
            guard status == 200 else { abort("RT session HTTP \(status).") }
            login = false
            busy = true
            window.orderOut(nil)
            sending = create
            view.callAsyncJavaScript(client + "\nreturn await runRT(input, create)", arguments:["input":input, "create":create], in:nil, in:.defaultClient) { [self] reply in
                guard case .success(let value) = reply, let result = value as? [String:Any] else {
                    abort("RT request interrupted.")
                }
                if let error = result["error"] as? String { stop(error) }
                guard let data = try? JSONSerialization.data(withJSONObject:result, options:[.withoutEscapingSlashes]) else { abort("RT response unavailable.") }
                print(String(decoding:data,as:UTF8.self))
                exit(0)
            }
        }
    }
}
MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let session = RTSession(client:client, input:input)
    session.start()
    withExtendedLifetime(session) { app.run() }
}
