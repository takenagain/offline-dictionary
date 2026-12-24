// ocr <file.pdf> <first page> <last page> <out.jsonl> : reads scanned pages with macOS's own text recognition.
// Writes one JSON line per page: {"page": n, "w": pixels, "h": pixels, "raw": [[left, top, right, bottom, confidence, text], ...], "corrected": [...]}
import CoreGraphics
import Foundation
import ImageIO
import Vision

let a = CommandLine.arguments
guard a.count == 5, let pdf = CGPDFDocument(URL(fileURLWithPath: a[1]) as CFURL), let first = Int(a[2]), let last = Int(a[3]) else {
  print("usage: ocr file.pdf first last out.jsonl"); exit(1)
}
FileManager.default.createFile(atPath: a[4], contents: nil)
let out = FileHandle(forWritingAtPath: a[4])!
for n in first...min(last, pdf.numberOfPages) {
  autoreleasepool {
    guard let page = pdf.page(at: n) else { return }
    let box = page.getBoxRect(.mediaBox)
    let scale = 400.0 / 72.0
    let w = Int((box.width * scale).rounded()), h = Int((box.height * scale).rounded())
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return }
    ctx.setFillColor(gray: 1, alpha: 1); ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.interpolationQuality = .high
    ctx.scaleBy(x: scale, y: scale); ctx.translateBy(x: -box.minX, y: -box.minY)
    ctx.drawPDFPage(page)
    guard let image = ctx.makeImage() else { return }
    if CommandLine.arguments[4].hasSuffix("-debug.jsonl") {
      let url = URL(fileURLWithPath: a[4] + ".p\(n).png") as CFURL
      if let d = CGImageDestinationCreateWithURL(url, "public.png" as CFString, 1, nil) { CGImageDestinationAddImage(d, image, nil); CGImageDestinationFinalize(d) }
    }
    // Read twice: letter by letter, and with the language model, which repairs common words but may change rare ones.
    func read(_ correct: Bool) -> [[Any]] {
      let req = VNRecognizeTextRequest()
      req.recognitionLevel = .accurate
      req.usesLanguageCorrection = correct
      req.recognitionLanguages = ["en-GB"]
      try? VNImageRequestHandler(cgImage: image, options: [:]).perform([req])
      return (req.results ?? []).compactMap { o in
        guard let t = o.topCandidates(1).first else { return nil }
        let b = o.boundingBox
        return [Int(b.minX * Double(w)), Int((1 - b.maxY) * Double(h)), Int(b.maxX * Double(w)), Int((1 - b.minY) * Double(h)),
          Double((t.confidence * 100).rounded()) / 100, t.string]
      }
    }
    let rec: [String: Any] = ["page": n, "w": w, "h": h, "raw": read(false), "corrected": read(true)]
    if let d = try? JSONSerialization.data(withJSONObject: rec, options: [.withoutEscapingSlashes]) { out.write(d); out.write("\n".data(using: .utf8)!) }
  }
}
