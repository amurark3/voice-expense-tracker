// Draws the picture on the "After you pay" page. Needs a Mac and no network:
// swift tools/qr.swift "https://bahi-khata-voice.vercel.app/#after-you-pay" > app/static/after-you-pay.svg
import CoreImage
import Foundation

let filter = CIFilter(name: "CIQRCodeGenerator")!
filter.setValue(Data(CommandLine.arguments[1].utf8), forKey: "inputMessage")
filter.setValue("M", forKey: "inputCorrectionLevel")
let image = filter.outputImage!
let size = Int(image.extent.width)
var pixels = [UInt8](repeating: 255, count: size * size)
CIContext(options: [.workingColorSpace: NSNull(), .outputColorSpace: NSNull()]).render(
  image, toBitmap: &pixels, rowBytes: size, bounds: image.extent, format: .R8, colorSpace: nil)
var path = ""
for y in 0..<size {
  for x in 0..<size where pixels[y * size + x] < 128 { path += "M\(x + 3) \(y + 3)h1v1h-1z" }
}
let side = size + 6
print("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 \(side) \(side)\" shape-rendering=\"crispEdges\">"
  + "<path fill=\"#fff\" d=\"M0 0h\(side)v\(side)H0z\"/><path d=\"\(path)\"/></svg>")
