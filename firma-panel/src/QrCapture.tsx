import { useCallback, useEffect, useRef, useState } from 'react'

type Detector = { detect: (video: HTMLVideoElement) => Promise<{ rawValue: string }[]> }
type DetectorConstructor = new (options: { formats: string[] }) => Detector
const detectorClass = () => (window as Window & { BarcodeDetector?: DetectorConstructor }).BarcodeDetector

function CameraView({ onRead, close }: { onRead: (value: string) => void; close: () => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    let stream: MediaStream | undefined
    let next: number | undefined

    async function start() {
      const Detector = detectorClass()
      const element = video.current
      if (!Detector || !element) return
      try {
        const detector = new Detector({ formats: ['qr_code'] })
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
        if (!active) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        element.srcObject = stream
        await element.play()

        async function scan() {
          if (!active || !element) return
          try {
            const codes = await detector.detect(element)
            if (!active) return
            const code = codes.find((item) => item.rawValue.startsWith('hali-yikama:delivery-qr:'))
            if (code) {
              onRead(code.rawValue)
              return
            }
            next = window.setTimeout(scan, 240)
          } catch {
            stream?.getTracks().forEach((track) => track.stop())
            if (active) setError('QR okunamadı. Müşterinin teslim kodunu yapıştırabilirsiniz.')
          }
        }
        void scan()
      } catch {
        stream?.getTracks().forEach((track) => track.stop())
        if (active) setError('Kamera açılamadı. Müşterinin teslim kodunu yapıştırabilirsiniz.')
      }
    }

    void start()
    return () => {
      active = false
      window.clearTimeout(next)
      stream?.getTracks().forEach((track) => track.stop())
    }
  }, [onRead])

  return <div className="courier-camera">
    <video ref={video} muted playsInline aria-label="QR kamera görünümü" />
    {error && <p role="alert">{error}</p>}
    <button type="button" onClick={close}>Kamerayı Kapat</button>
  </div>
}

export default function QrCapture({ onRead }: { onRead: (value: string) => void }) {
  const [open, setOpen] = useState(false)
  const read = useCallback((value: string) => { setOpen(false); onRead(value) }, [onRead])
  if (!detectorClass() || !navigator.mediaDevices?.getUserMedia) return null
  return open
    ? <CameraView onRead={read} close={() => setOpen(false)} />
    : <button type="button" onClick={() => setOpen(true)}>Kamerayla Oku</button>
}
