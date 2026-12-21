// Arka uç çağrıları ve küçük yardımcılar. Uç noktalar docs/API.md sözleşmesine birebir uyar.
import { useState } from 'react'

const UNREACHABLE =
  'Arka uç sunucusuna ulaşılamadı. FastAPI sunucusunun 8000 portunda çalıştığından emin olun.'

// fetch sarmalayıcı: JSON gönderir, hata durumunda Türkçe mesajlı ve HTTP kodlu Error fırlatır.
export async function api(path, { method = 'GET', body } = {}) {
  const isForm = body instanceof FormData
  let res
  try {
    res = await fetch(path, {
      method,
      headers: body && !isForm ? { 'Content-Type': 'application/json' } : undefined,
      body: isForm ? body : body && JSON.stringify(body),
    })
  } catch {
    throw Object.assign(new Error(UNREACHABLE), { status: 0 })
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) throw Object.assign(new Error(errorText(res.status, data)), { status: res.status })
  if (data === null) throw Object.assign(new Error('Arka uçtan geçersiz yanıt alındı.'), { status: res.status })
  return data
}

function errorText(status, data) {
  const detail = data?.detail
  if (detail === 'Not Found') return `Uç nokta bulunamadı (HTTP 404). Arka uç bu işlemi henüz desteklemiyor olabilir.`
  if (typeof detail === 'string') return detail
  // FastAPI doğrulama hatası (422): alan listesi döner.
  if (Array.isArray(detail)) return 'Geçersiz istek: ' + detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('; ')
  // Gövdesiz 5xx yanıtı: proxy arka uca bağlanamadı ya da sunucu çöktü.
  if (status >= 500) return `${UNREACHABLE} (HTTP ${status})`
  return `İstek başarısız oldu (HTTP ${status}).`
}

// Çıktı dosyaları sabit adlı olabilir; tarayıcı önbelleğini atlatmak için zaman damgası eklenir.
export const withStamp = (url) => url && `${url}${url.includes('?') ? '&' : '?'}t=${Date.now()}`

export const fmt = (v, digits = 2) => (v == null || Number.isNaN(Number(v)) ? '-' : Number(v).toFixed(digits))

// Bir panelin istek durumunu tutar: hangi işlem sürüyor ve son hata mesajı.
export function useAction() {
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  async function run(name, fn) {
    setBusy(name)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(null)
    }
  }
  return { busy, error, setError, run }
}

export const METHODS = { mean_ratio: 'Ortalama oran', linear_regression: 'Doğrusal regresyon' }

// calibration.json içinden seçili yöntemin katsayıları: ortalama oranda b = 0.
export function profileScale(cal) {
  const method = cal.selected_method
  const lr = cal.linear_regression ?? {}
  return method === 'linear_regression'
    ? { method, k: lr.slope_a, b: lr.intercept_b_mm }
    : { method, k: cal.mean_ratio?.mm_per_pixel, b: 0 }
}
