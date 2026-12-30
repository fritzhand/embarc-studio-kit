// How far the lips are open in each frame, from macOS's own face tracking (the Vision framework).
//   lips <video> <start seconds> <length seconds>     prints "time opening" per frame, and -1 when it sees no face
// lipsync.py builds this once and runs it. The biggest face in the frame is the one it reads.
import AVFoundation
import Vision
let a=CommandLine.arguments; let asset=AVURLAsset(url:URL(fileURLWithPath:a[1])); let s=Double(a[2])!,d=Double(a[3])!
let r=try! AVAssetReader(asset:asset); r.timeRange=CMTimeRange(start:CMTime(seconds:s,preferredTimescale:600),duration:CMTime(seconds:d,preferredTimescale:600))
let o=AVAssetReaderTrackOutput(track:asset.tracks(withMediaType:.video)[0],outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange])
r.add(o); r.startReading()
while let b=o.copyNextSampleBuffer(){ autoreleasepool{
 let t=CMSampleBufferGetPresentationTimeStamp(b).seconds; guard let p=CMSampleBufferGetImageBuffer(b) else {return}
 let q=VNDetectFaceLandmarksRequest(); try? VNImageRequestHandler(cvPixelBuffer:p,options:[:]).perform([q])
 var v = -1.0
 if let f=q.results?.max(by:{$0.boundingBox.width<$1.boundingBox.width}), let l=f.landmarks?.innerLips { let y=l.normalizedPoints.map{Double($0.y)}; v=y.max()! - y.min()! }
 print(String(format:"%.4f %.5f",t,v)) } }
