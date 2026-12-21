import { useCallback, useEffect, useState } from 'react'
import { api, fmt, METHODS } from './api.js'
import CalibrationPanel from './CalibrationPanel.jsx'
import MeasurementPanel from './MeasurementPanel.jsx'

const TABS = [
  ['calibration', 'Kalibrasyon'],
  ['measurement', 'Som Telli Ölçüm'],
]

// Uygulama kabuğu: sekmeler ve iki ekranın paylaştığı aktif kalibrasyon profili burada tutulur.
export default function App() {
  const [tab, setTab] = useState('calibration')
  const [cal, setCal] = useState({ status: 'loading' })

  const loadCal = useCallback(async () => {
    setCal((c) => ({ ...c, status: 'loading' }))
    try {
      setCal({ status: 'ok', data: await api('/api/calibration/active') })
    } catch (e) {
      // 404: henüz kaydedilmiş profil yok; diğer hatalar arka uca ulaşılamadığını gösterir.
      setCal({ status: e.status === 404 ? 'none' : 'error', error: e.message })
    }
  }, [])

  useEffect(() => {
    loadCal()
  }, [loadCal])

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>Kablo İzolasyon Ölçüm Sistemi</h1>
          <p>Optik kesit ölçümü · CS-6T kalibrasyonu · som telli kablo</p>
        </div>
        <CalibrationChip cal={cal} />
      </header>

      <nav className="tabs" role="tablist" aria-label="Modüller">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            id={`tab-${key}`}
            aria-selected={tab === key}
            aria-controls={`panel-${key}`}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </nav>

      {/* İki panel de bağlı kalır; sekme değişince form ve sonuçlar kaybolmaz. */}
      <main>
        <div role="tabpanel" id="panel-calibration" aria-labelledby="tab-calibration" hidden={tab !== 'calibration'}>
          <CalibrationPanel onSaved={loadCal} onGoMeasure={() => setTab('measurement')} />
        </div>
        <div role="tabpanel" id="panel-measurement" aria-labelledby="tab-measurement" hidden={tab !== 'measurement'}>
          <MeasurementPanel cal={cal} onReloadCal={loadCal} onGoCalibrate={() => setTab('calibration')} />
        </div>
      </main>
    </div>
  )
}

function CalibrationChip({ cal }) {
  const d = cal.data
  const text = {
    loading: 'Yükleniyor',
    ok: d && `${METHODS[d.method] ?? d.method} · ${fmt(d.method === 'linear_regression' ? d.slope_a : d.mm_per_pixel, 6)} mm/piksel`,
    none: 'Yok, önce kalibre edin',
    error: 'Arka uca ulaşılamadı',
  }[cal.status]
  return (
    <div className={`chip ${cal.status}`} role="status">
      <span className="dot" aria-hidden="true" />
      <span>
        <small>Aktif kalibrasyon</small>
        {text}
      </span>
    </div>
  )
}
