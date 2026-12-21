import { useState } from 'react'
import { api, fmt, profileScale, useAction, withStamp, METHODS } from './api.js'
import ImageSource, { Figure } from './ImageSource.jsx'

const MIN_N = 6
const today = () => new Date().toLocaleDateString('sv-SE') // yerel tarih, YYYY-AA-GG
const defaultForm = () => ({ cable_type: 'som_telli', section_id: 'SOM-2026-001', section_date: today(), n_measurements: String(MIN_N) })

// Som telli ölçüm ekranı: aktif kalibrasyonla izolasyon kalınlığını ve eksen kaçıklığını ölçer.
export default function MeasurementPanel({ cal, onReloadCal, onGoCalibrate }) {
  const [image, setImage] = useState(null)
  const [form, setForm] = useState(defaultForm)
  const [result, setResult] = useState(null)
  const [report, setReport] = useState(null)
  const { busy, error, setError, run } = useAction()

  const n = Number(form.n_measurements)
  const nValid = Number.isInteger(n) && n >= MIN_N
  const canRun = image && cal.status === 'ok' && nValid && form.section_id.trim() && form.section_date
  const setField = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const changeImage = (img) => {
    setImage(img)
    setResult(null)
    setReport(null)
  }

  const measure = () =>
    run('run', async () => {
      const body = { image_name: image.image_name, ...form, section_id: form.section_id.trim(), n_measurements: n }
      const r = await api('/api/measurement/run', { method: 'POST', body })
      setResult({ ...r, annotated_url: withStamp(r.annotated_url) })
      setReport(null)
    })

  const exportReport = () =>
    run('report', async () => {
      const r = await api('/api/measurement/report', { method: 'POST', body: {} })
      setReport({ json_url: withStamp(r.json_url), csv_url: withStamp(r.csv_url), image_url: withStamp(r.image_url) })
    })

  const reset = () => {
    changeImage(null)
    setForm(defaultForm())
    setError(null)
    onReloadCal()
  }

  return (
    <div className="workspace">
      <form className="controls" onSubmit={(e) => e.preventDefault()}>
        <ActiveCalibration cal={cal} onReload={onReloadCal} onGoCalibrate={onGoCalibrate} />

        <ImageSource kind="cable" image={image} onChange={changeImage} run={run} busy={busy} />

        <section className="group">
          <h3>Kesit bilgileri</h3>
          <label className="field">
            <span>Kablo tipi</span>
            <select value={form.cable_type} onChange={setField('cable_type')}>
              <option value="som_telli">Som Telli</option>
            </select>
          </label>
          <label className="field">
            <span>Kesit ID</span>
            <input value={form.section_id} onChange={setField('section_id')} aria-invalid={!form.section_id.trim()} />
          </label>
          <label className="field">
            <span>Kesit alınma tarihi</span>
            <input type="date" value={form.section_date} onChange={setField('section_date')} />
          </label>
          <label className="field">
            <span>Ölçüm sayısı N</span>
            <input
              type="number"
              min={MIN_N}
              step="1"
              value={form.n_measurements}
              onChange={setField('n_measurements')}
              aria-invalid={!nValid}
            />
          </label>
          <p className={`hint${nValid ? '' : ' error-text'}`}>
            {nValid ? `Ölçümler ${fmt(360 / n, 1)}° aralıkla, en ince noktadan başlar.` : `N en az ${MIN_N} olan bir tam sayı olmalıdır.`}
          </p>
        </section>

        <div className="actions sticky">
          <button type="button" className="primary" onClick={measure} disabled={!canRun || !!busy}>
            {busy === 'run' ? 'Hesaplanıyor...' : 'Hesapla'}
          </button>
          <button type="button" className="primary" onClick={exportReport} disabled={!result || !!busy}>
            {busy === 'report' ? 'Hazırlanıyor...' : 'Rapor Oluştur'}
          </button>
          <button type="button" onClick={reset} disabled={!!busy}>
            Yenile
          </button>
        </div>
      </form>

      <div className="results" aria-live="polite">
        {error && <p className="notice error" role="alert">{error}</p>}
        {report && (
          <div className="notice success">
            <span>Rapor oluşturuldu.</span>
            <span className="notice-actions">
              <a href={report.json_url} download>measurement.json</a>
              {report.csv_url && <a href={report.csv_url} download>CSV</a>}
              <a href={report.image_url} download>Açıklamalı görsel</a>
            </span>
          </div>
        )}
        {result ? <MeasurementResult result={result} /> : !error && <EmptyState />}
      </div>
    </div>
  )
}

function ActiveCalibration({ cal, onReload, onGoCalibrate }) {
  const d = cal.data
  const s = d && profileScale(d)
  const savedAt = d?.created_at
  return (
    <section className={`group calibration-box ${cal.status}`}>
      <h3>Aktif kalibrasyon profili</h3>
      {cal.status === 'loading' && <p className="hint">Profil yükleniyor...</p>}
      {cal.status === 'ok' && (
        <dl className="metrics compact">
          <div><dt>Yöntem</dt><dd>{METHODS[s.method] ?? s.method}</dd></div>
          <div><dt>mm/piksel</dt><dd className="num">{fmt(s.k, 6)}</dd></div>
          {s.method === 'linear_regression' && <div><dt>b (mm)</dt><dd className="num">{fmt(s.b, 4)}</dd></div>}
          <div><dt>Kaynak</dt><dd>{d.target_name} · {d.image_name}</dd></div>
          {d.image_size_px && <div><dt>Çözünürlük</dt><dd className="num">{d.image_size_px.join(' × ')} px</dd></div>}
          {savedAt && <div><dt>Kayıt</dt><dd className="num">{savedAt.replace('T', ' ').slice(0, 16)}</dd></div>}
        </dl>
      )}
      {cal.status === 'none' && (
        <p className="notice warning">Önce kalibrasyon yapın. Aktif profil olmadan ölçüm yapılamaz.</p>
      )}
      {cal.status === 'error' && <p className="notice error">{cal.error}</p>}
      <div className="actions">
        <button type="button" onClick={onReload} disabled={cal.status === 'loading'}>Profili Yükle</button>
        {cal.status !== 'ok' && <button type="button" onClick={onGoCalibrate}>Kalibrasyona git</button>}
      </div>
    </section>
  )
}

function EmptyState() {
  return (
    <div className="empty-state">
      <p>Henüz ölçüm sonucu yok.</p>
      <ol>
        <li>Aktif kalibrasyon profilinin yüklendiğini kontrol edin.</li>
        <li>Görüntü Al ile bir som telli kablo kesiti yükleyin.</li>
        <li>Kesit bilgilerini girip Hesapla ile ölçün.</li>
      </ol>
    </div>
  )
}

function MeasurementResult({ result: r }) {
  const angles = r.measurement_angles_deg ?? []
  const point = (p) => (p ? `(${fmt(p[0], 1)}, ${fmt(p[1], 1)})` : '-')
  return (
    <>
      {r.warnings?.map((w) => <p className="notice warning" key={w}>{w}</p>)}

      <div className="kpis">
        <Kpi label="En ince nokta t_min" value={fmt(r.min_thickness_mm, 3)} unit="mm" sub={`θ_min = ${fmt(r.min_thickness_angle_deg, 1)}°`} accent />
        <Kpi label="Ortalama kalınlık" value={fmt(r.mean_thickness_mm, 3)} unit="mm" sub={`maks. ${fmt(r.max_thickness_mm, 3)} mm`} />
        <Kpi label="Dış çap" value={fmt(r.outer_diameter_mm, 3)} unit="mm" sub={`${fmt(r.outer_diameter_px, 1)} px`} />
        <Kpi label="İç çap" value={fmt(r.inner_diameter_mm, 3)} unit="mm" sub={`${fmt(r.inner_diameter_px, 1)} px`} />
        <Kpi label="Eksen kaçıklığı e" value={fmt(r.eccentricity_mm, 3)} unit="mm" sub={`${fmt(r.eccentricity_px, 1)} px`} />
      </div>

      <div className="split">
        <section className="card">
          <h3>Açısal kalınlık ölçümleri (N = {r.thickness_measurements_mm.length})</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>Açı (°)</th><th>Kalınlık (mm)</th><th></th></tr>
              </thead>
              <tbody>
                {r.thickness_measurements_mm.map((t, i) => (
                  <tr key={i} className={t === r.min_thickness_mm ? 'row-min' : undefined}>
                    <td>{i + 1}</td>
                    <td>{fmt(angles[i], 1)}</td>
                    <td>{fmt(t, 3)}</td>
                    <td className="row-tag">{t === r.min_thickness_mm ? 'min' : t === r.max_thickness_mm ? 'maks' : ''}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr><td colSpan="2">Min / Maks / Ort.</td><td colSpan="2">{fmt(r.min_thickness_mm, 3)} / {fmt(r.max_thickness_mm, 3)} / {fmt(r.mean_thickness_mm, 3)}</td></tr>
              </tfoot>
            </table>
          </div>
        </section>

        <section className="card">
          <h3>Geometri ve kalibrasyon</h3>
          <dl className="metrics">
            <div><dt>Dış merkez O1 (px)</dt><dd className="num">{point(r.outer_center_px)}</dd></div>
            <div><dt>İç merkez O2 (px)</dt><dd className="num">{point(r.inner_center_px)}</dd></div>
            <div><dt>Kesit ID</dt><dd>{r.section_id}</dd></div>
            <div><dt>Kesit tarihi</dt><dd className="num">{r.section_date}</dd></div>
            <div><dt>Görüntü</dt><dd>{r.image_name}</dd></div>
            <div><dt>Görüntü boyutu</dt><dd className="num">{r.image_size_px?.join(' × ')} px</dd></div>
            <div><dt>Kalibrasyon yöntemi</dt><dd>{METHODS[r.calibration?.method] ?? r.calibration?.method}</dd></div>
            <div><dt>Kullanılan mm/piksel</dt><dd className="num">{fmt(r.calibration?.mm_per_pixel, 6)}</dd></div>
            {r.calibration?.method === 'linear_regression' && (
              <div><dt>Kesişim b (mm)</dt><dd className="num">{fmt(r.calibration.intercept_b_mm, 4)}</dd></div>
            )}
            <div><dt>Çözünürlük çarpanı</dt><dd className="num">{fmt(r.calibration?.resolution_scale, 4)}</dd></div>
            <div><dt>Kalibrasyon görüntüsü</dt><dd>{r.calibration?.calibration_image}</dd></div>
          </dl>
        </section>
      </div>

      <Figure url={r.annotated_url} caption="Açıklamalı kesit görseli" />
    </>
  )
}

function Kpi({ label, value, unit, sub, accent }) {
  return (
    <div className={`kpi${accent ? ' accent' : ''}`}>
      <span className="kpi-label">{label}</span>
      <span className="kpi-value num">
        {value}
        <small>{unit}</small>
      </span>
      <span className="kpi-sub num">{sub}</span>
    </div>
  )
}
