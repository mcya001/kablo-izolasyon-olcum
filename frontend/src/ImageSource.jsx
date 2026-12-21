import { useRef } from 'react'
import { api, withStamp } from './api.js'

// Görüntü kaynağı: kamera simülasyonu (Görüntü Al) ya da dosya yükleme, altında önizleme.
export default function ImageSource({ kind, image, onChange, run, busy }) {
  const fileInput = useRef(null)
  const accept = (data) => onChange({ ...data, image_url: withStamp(data.image_url) })

  const capture = () => run('capture', async () => accept(await api(`/api/capture/${kind}`)))

  const upload = (e) => {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    run('upload', async () => accept(await api(`/api/upload/${kind}`, { method: 'POST', body: form })))
  }

  return (
    <section className="group">
      <h3>Görüntü</h3>
      <div className="actions">
        <button type="button" className="primary" onClick={capture} disabled={!!busy}>
          {busy === 'capture' ? 'Alınıyor...' : 'Görüntü Al'}
        </button>
        <button type="button" onClick={() => fileInput.current.click()} disabled={!!busy}>
          {busy === 'upload' ? 'Yükleniyor...' : 'Dosya Yükle'}
        </button>
        <input ref={fileInput} type="file" accept="image/*" hidden onChange={upload} />
      </div>
      {image ? (
        <figure className="preview">
          <img src={image.image_url} alt={`Seçili görüntü: ${image.image_name}`} />
          <figcaption>
            <span>{image.image_name}</span>
            <span className="num">
              {image.width} × {image.height} px
            </span>
          </figcaption>
        </figure>
      ) : (
        <p className="empty">Görüntü seçilmedi. Kamera simülasyonu için Görüntü Al düğmesini kullanın.</p>
      )}
    </section>
  )
}

// Arka ucun ürettiği bir sonuç görseli; tıklanınca tam boyutta açılır.
export function Figure({ url, caption }) {
  if (!url) return null
  return (
    <figure className="card figure">
      <a href={url} target="_blank" rel="noreferrer" title="Tam boyutta aç">
        <img src={url} alt={caption} />
      </a>
      <figcaption>{caption}</figcaption>
    </figure>
  )
}
