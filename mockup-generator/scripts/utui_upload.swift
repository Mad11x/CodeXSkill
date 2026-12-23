import AppKit
import Vision
import ImageIO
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

// Vision normalizes a whole screen to its model input. Also scan overlapping
// crops at avatar scale. CGImage crops use top-left coordinates, Vision uses bottom-left.
func faceMasks(in image: CGImage) -> [CGRect] {
    let width = image.width, height = image.height
    var masks: [CGRect] = []
    func scan(_ part: CGImage, left: Int, bottom: Int) {
        let request = VNDetectFaceRectanglesRequest()
        do {
            try VNImageRequestHandler(cgImage:part, options:[:]).perform([request])
        } catch {
            fail("Face detection failed: \\(error.localizedDescription). No upload.")
        }
        guard let faces = request.results else { fail("Face check unavailable. No upload.") }
        for face in faces {
            let box = VNImageRectForNormalizedRect(face.boundingBox, part.width, part.height)
                .offsetBy(dx:CGFloat(left), dy:CGFloat(bottom))
            masks.append(box.insetBy(dx:-max(3, box.width * 0.18), dy:-max(3, box.height * 0.25)))
        }
    }
    scan(image, left:0, bottom:0)
    let side = 512, overlap = 112
    guard max(width, height) > side else { return masks }
    func starts(_ length: Int) -> [Int] {
        let last = max(0, length - side)
        return Array(stride(from:0, to:last, by:side-overlap)) + [last]
    }
    let tileWidth = min(width, side), tileHeight = min(height, side)
    for y in starts(height) {
        for x in starts(width) {
            autoreleasepool {
                let area = CGRect(x:x, y:y, width:tileWidth, height:tileHeight)
                guard let tile = image.cropping(to:area) else { fail("Cannot inspect image tile.") }
                scan(tile, left:x, bottom:height-y-tileHeight)
            }
        }
    }
    return masks
}

// Whole-screen, tile and manual checks can mark the same face. Combine duplicates
// so the translucent tiles align and cover the entire checked area.
func combinedMasks(_ masks: [CGRect], bounds: CGRect) -> [CGRect] {
    var regions: [CGRect] = []
    for mask in masks {
        var region = mask.integral.intersection(bounds)
        guard !region.isEmpty else { fail("Invalid face region.") }
        while let i = regions.firstIndex(where: { other in
            let common = region.intersection(other)
            return !common.isEmpty && common.width * common.height >=
                0.65 * min(region.width * region.height, other.width * other.height)
        }) {
            region = region.union(regions.remove(at:i))
        }
        regions.append(region)
    }
    return regions
}

// Blend a coarse mosaic over an opaque, heavily blurred base, never over the face.
func drawMosaic(_ region: CGRect, image: CGImage, into context: CGContext) {
    let crop = CGRect(x:region.minX, y:CGFloat(image.height) - region.maxY,
                      width:region.width, height:region.height)
    guard let photo = image.cropping(to:crop) else { fail("Cannot sample face region.") }
    func reduced(_ block: CGFloat) -> CGImage {
        let cols = max(1, Int((region.width / block).rounded()))
        let rows = max(1, Int((region.height / block).rounded()))
        guard let small = CGContext(data:nil, width:cols, height:rows, bitsPerComponent:8,
                                    bytesPerRow:0, space:CGColorSpace(name:CGColorSpace.sRGB)!,
                                    bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)
            else { fail("Cannot allocate mosaic.") }
        let box = CGRect(x:0, y:0, width:cols, height:rows)
        small.setFillColor(gray:1, alpha:1)
        small.fill(box)
        small.interpolationQuality = .high
        small.draw(photo, in:box)
        guard let result = small.makeImage() else { fail("Cannot render mosaic.") }
        return result
    }
    let block = max(5, min(region.width, region.height) / 10)
    context.saveGState()
    context.setBlendMode(.copy)
    context.interpolationQuality = .high
    context.draw(reduced(block * 3), in:region)
    context.setBlendMode(.normal)
    context.setAlpha(0.74)
    context.interpolationQuality = .none
    context.draw(reduced(block), in:region)
    context.restoreGState()
}

// --prepare is strictly local. Report only the path to use for every downstream step.
func prepareImage(_ data: Data, source: URL, output: URL?, extra: [String]) {
    guard let input = CGImageSourceCreateWithData(data as CFData, nil),
          CGImageSourceGetCount(input) == 1,
          let props = CGImageSourceCopyPropertiesAtIndex(input, 0, nil) as? [String:Any],
          let w = props[kCGImagePropertyPixelWidth as String] as? Int,
          let h = props[kCGImagePropertyPixelHeight as String] as? Int,
          w > 0, h > 0, w <= 80000000 / h else {
        fail("Cannot check this image. Use a single still image up to 80 megapixels.")
    }
    let options: [CFString:Any] = [kCGImageSourceCreateThumbnailFromImageAlways:true,
                                   kCGImageSourceCreateThumbnailWithTransform:true,
                                   kCGImageSourceThumbnailMaxPixelSize:max(w,h)]
    guard let pixels = CGImageSourceCreateThumbnailAtIndex(input, 0, options as CFDictionary)
        else { fail("Cannot orient image for face detection.") }
    let width = pixels.width, height = pixels.height
    let bounds = CGRect(x:0, y:0, width:width, height:height)
    var masks = faceMasks(in:pixels)
    // Additional visually identified faces, in top-left display coordinates.
    for spec in extra {
        let parts = spec.split(separator:",", omittingEmptySubsequences:false)
        let values = parts.compactMap { Int($0) }
        guard values.count == 4, parts.count == 4,
              values[0] >= 0, values[1] >= 0, values[2] > 0, values[3] > 0,
              values[2] <= width - values[0], values[3] <= height - values[1] else {
            fail("Expected an in-bounds x,y,width,height rectangle in display pixels.")
        }
        masks.append(CGRect(x:values[0], y:height-values[1]-values[3], width:values[2], height:values[3]))
    }
    guard let output else {
        if !masks.isEmpty { fail("FACE_DETECTED: run --prepare and inspect the masked copy before uploading.") }
        return
    }
    if masks.isEmpty { print(source.path); return }
    guard output.pathExtension.lowercased() == "png",
          let context = CGContext(data:nil, width:width, height:height, bitsPerComponent:8,
                                  bytesPerRow:0, space:CGColorSpace(name:CGColorSpace.sRGB)!,
                                  bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)
        else { fail("Cannot prepare masked PNG.") }
    context.draw(pixels, in:bounds)
    context.setShouldAntialias(false)
    for region in combinedMasks(masks, bounds:bounds) {
        drawMosaic(region, image:pixels, into:context)
    }
    // Encode only the flattened pixels. Do not carry over EXIF thumbnails or extra frames.
    let buffer = NSMutableData()
    guard let result = context.makeImage(),
          let dest = CGImageDestinationCreateWithData(buffer, "public.png" as CFString, 1, nil)
        else { fail("Cannot encode masked image.") }
    CGImageDestinationAddImage(dest, result, nil)
    guard CGImageDestinationFinalize(dest) else { fail("Cannot finalize masked image.") }
    do { try (buffer as Data).write(to:output, options:.withoutOverwriting) }
    catch { fail("Cannot save masked copy. Use a fresh path in a private directory.") }
    print(output.path)
}

let args = CommandLine.arguments
let preparing = args.dropFirst().first == "--prepare"
guard preparing ? args.count >= 4 : args.count == 2 else {
    fail("Usage: utui_upload [--prepare INPUT OUTPUT.png [x,y,w,h ...] | FINAL]")
}
let file = URL(fileURLWithPath:args[preparing ? 2 : 1])
guard let bytes=try? Data(contentsOf:file,options:[]), !bytes.isEmpty, bytes.count<=104857600 else {fail("Missing or oversized image. Limit 100 MiB.")}
let mime: String
if bytes.starts(with:[137,80,78,71,13,10,26,10]) {mime="image/png"}
else if bytes.starts(with:[255,216,255]) {mime="image/jpeg"}
else {fail("Use a PNG or JPEG image.")}
if preparing {
    prepareImage(bytes, source:file, output:URL(fileURLWithPath:args[3]), extra:Array(args.dropFirst(4)))
    exit(0)
}
prepareImage(bytes, source:file, output:nil, extra:[])
MainActor.assumeIsolated {
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
let client=Client(bytes,mime)
client.begin()
withExtendedLifetime(client) { app.run() }
}
