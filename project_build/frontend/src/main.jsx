import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'

// The seed script prints /#token=...; adopt it once, then clean the URL.
const m = location.hash.match(/token=([\w-]+)/)
if (m) {
  localStorage.setItem('vm_token', m[1])
  localStorage.removeItem('vm_settings')
  history.replaceState(null, '', '/')
}
// No StrictMode: it runs effects twice in development, which would start the microphone twice.
createRoot(document.getElementById('root')).render(<App />)
