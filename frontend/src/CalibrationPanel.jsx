import { useState } from 'react'
import { api, fmt, useAction, withStamp, METHODS } from './api.js'
import ImageSource, { Figure } from './ImageSource.jsx'

const DEFAULT_TARGET = 'CS-6T'
const DEFAULT_DIAMETERS = ['12.70', '9.53', '6.35']
const CIRCLE_LABELS = ['Büyük daire (0.500 in)', 'Orta daire (0.375 in)', 'Küçük daire (0.250 in)']

// Kalibrasyon ekranı: CS-6T görüntüsünden iki yöntemle mm/piksel hesaplar ve aktif profili kaydeder.
export default function CalibrationPanel({ onSaved, onGoMeasure }) {
  const [image, setImage] = useState(null)
  const [target, setTarget] = useState(DEFAULT_TARGET)
  const [diameters, setDiameters] = useState(DEFAULT_DIAMETERS)
  const [method, setMethod] = useState('mean_ratio')
  const [result, setResult] = useState(null)
  const [saved, setSaved] = useState(null)
  const { busy, error, setError, run } = useAction()

  const known = diameters.map(Number)
  const diametersValid = known.every((d) => d > 0)

  const changeImage = (img) => {
    setImage(img)
    setResult(null)
    setSaved(null)
  }

  const calibrate = () =>
    run('run', async () => {
      const body = { image_name: image.image_name, target_name: target, known_diameters_mm: known, method }
      const r = await api('/api/calibration/run', { method: 'POST', body })
      setResult({ ...r, overlay_url: withStamp(r.overlay_url), plot_url: withStamp(r.plot_url) })
      setSaved(null)
    })

  const save = () =>
    run('save', async () => {
      const r = await api('/api/calibration/save', { method: 'POST', body: { method } })
      setSaved({ ...r, json_url: withStamp(r.json_url) })
      onSaved()
    })

  const reset = () => {
    changeImage(null)
    setTarget(DEFAULT_TARGET)
    setDiameters(DEFAULT_DIAMETERS)
    setMethod('mean_ratio')
    setError(null)
  }

  return (
    <div className="workspace">
      <form className="controls" onSubmit={(e) => e.preventDefault()}>
        <ImageSource kind="calibration" image={image} onChange={changeImage} run={run} busy={busy} />

        <section className="group">
          <h3>Kalibrasyon hedefi</h3>
          <label className="field">
            <span>Hedef adı</span>
            <input value={target} onChange={(e) => setTarget(e.target.value)} />
          </label>
          {CIRCLE_LABELS.map((label, i) => (
            <label className="field" key={label}>
              <span>{label}</span>
              <span className="unit-input">
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={diameters[i]}
                  aria-invalid={!(known[i] > 0)}
                  onChange={(e) => setDiameters(diameters.map((d, j) => (j === i ? e.target.value : d)))}
                />
                <span>mm</span>
              </span>
            </label>
          ))}
          {!diametersValid && <p className="hint error-text">Çaplar sıfırdan büyük olmalıdır.</p>}
        </section>

        <section className="group">
          <h3>Aktif yöntem</h3>
          <div className="segmented" role="radiogroup" aria-label="Aktif yöntem">
            {Object.entries(METHODS).map(([key, label]) => (
              <label key={key} className={method === key ? 'on' : ''}>
                <input type="radio" name="cal-method" value={key} checked={method === key} onChange={() => setMethod(key)} />
                {label}
              </label>
            ))}
          </div>
          <p className="hint">İki yöntem her zaman birlikte hesaplanır; seçim kaydedilecek profili belirler.</p>
        </section>

        <div className="actions sticky">
          <button type="button" className="primary" onClick={calibrate} disabled={!image || !diametersValid || !!busy}>
            {busy === 'run' ? 'Hesaplanıyor...' : 'Kalibre Et'}
          </button>
          <button type="button" className="primary" onClick={save} disabled={!result || !!busy}>
            {busy === 'save' ? 'Kaydediliyor...' : 'Kaydet / Ölçüme Aktar'}
          </button>
          <button type="button" onClick={reset} disabled={!!busy}>
            Yenile
          </button>
        </div>
      </form>

      <div className="results" aria-live="polite">
        {error && <p className="notice error" role="alert">{error}</p>}
        {saved && (
          <div className="notice success">
            <span>
              Kalibrasyon kaydedildi ve ölçüm modülüne aktarıldı. Yöntem: {METHODS[saved.selected_method] ?? METHODS[method]}.
            </span>
            <span className="notice-actions">
              <a href={saved.json_url} target="_blank" rel="noreferrer">calibration.json</a>
              <button type="button" onClick={onGoMeasure}>Ölçüm ekranına geç</button>
            </span>
          </div>
        )}
        {result ? <CalibrationResult result={result} method={method} /> : !error && <EmptyState />}
      </div>
    </div>
  )
}

function EmptyState() {
  return (
    <div className="empty-state">
      <p>Henüz kalibrasyon sonucu yok.</p>
      <ol>
        <li>Görüntü Al ile bir CS-6T görüntüsü yükleyin.</li>
        <li>Kalibre Et ile üç büyük daireyi tespit edin.</li>
        <li>Yöntemi seçip Kaydet / Ölçüme Aktar ile profili etkinleştirin.</li>
      </ol>
    </div>
  )
}

function CalibrationResult({ result, method }) {
  const mr = result.mean_ratio
  const lr = result.linear_regression
  return (
    <>
      <div className="method-cards">
        <MethodCard title={METHODS.mean_ratio} selected={method === 'mean_ratio'} rows={[
          ['k̄ (mm/piksel)', fmt(mr.mm_per_pixel, 6)],
          ['σk (mm/piksel)', fmt(mr.std, 6)],
          ['MAE (mm)', fmt(mr.mae_mm, 4)],
          ['RMSE (mm)', fmt(mr.rmse_mm, 4)],
          ['Maks. hata (%)', fmt(mr.max_error_pct, 3)],
        ]} />
        <MethodCard title={METHODS.linear_regression} selected={method === 'linear_regression'} rows={[
          ['Eğim a (mm/piksel)', fmt(lr.slope_a, 6)],
          ['Kesişim b (mm)', fmt(lr.intercept_b_mm, 4)],
          ['R²', fmt(lr.r_squared, 6)],
          ['MAE (mm)', fmt(lr.mae_mm, 4)],
          ['RMSE (mm)', fmt(lr.rmse_mm, 4)],
          ['Maks. hata (%)', fmt(lr.max_error_pct, 3)],
          ...(lr.origin_fit
            ? [
                ['Orijinden k_reg (mm/piksel)', fmt(lr.origin_fit.k_reg, 6)],
                ['k_reg MAE (mm)', fmt(lr.origin_fit.mae_mm, 4)],
              ]
            : []),
        ]} />
      </div>

      <section className="card">
        <h3>Daire bazında sonuçlar</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th rowSpan="2">Gerçek çap (mm)</th>
                <th rowSpan="2">Çap (piksel)</th>
                <th rowSpan="2">kᵢ (mm/piksel)</th>
                <th colSpan="3">Ortalama oran</th>
                <th colSpan="3">Doğrusal regresyon</th>
              </tr>
              <tr>
                <th>Tahmin (mm)</th><th>Hata (mm)</th><th>Hata (%)</th>
                <th>Tahmin (mm)</th><th>Hata (mm)</th><th>Hata (%)</th>
              </tr>
            </thead>
            <tbody>
              {/* circles, k_values ve per_circle dizileri aynı sırada (küçükten büyüğe) gelir. */}
              {result.circles.map((c, i) => {
                const m = mr.per_circle?.[i] ?? {}
                const g = lr.per_circle?.[i] ?? {}
                return (
                  <tr key={c.true_mm}>
                    <td>{fmt(c.true_mm, 2)}</td>
                    <td>{fmt(c.diameter_px, 1)}</td>
                    <td>{fmt(mr.k_values?.[i], 6)}</td>
                    <td>{fmt(m.predicted_mm, 3)}</td>
                    <td>{fmt(m.abs_error_mm, 4)}</td>
                    <td>{fmt(m.error_pct, 3)}</td>
                    <td>{fmt(g.predicted_mm, 3)}</td>
                    <td>{fmt(g.abs_error_mm, 4)}</td>
                    <td>{fmt(g.error_pct, 3)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      <div className="figures">
        <Figure url={result.overlay_url} caption="Tespit edilen daireler" />
        <Figure url={result.plot_url} caption="Kalibrasyon grafiği" />
      </div>
    </>
  )
}

function MethodCard({ title, selected, rows }) {
  return (
    <section className={`card method${selected ? ' selected' : ''}`}>
      <h3>
        {title}
        {selected && <span className="tag">Seçili</span>}
      </h3>
      <dl className="metrics">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd className="num">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
