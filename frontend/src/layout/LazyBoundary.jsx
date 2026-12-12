// lazy で読む画面の chunk の取得が失敗した時の最小の ErrorBoundary。 失敗した画面だけ閉じて更新を促し、
// 裏で動いている chat / streaming を生き残らせる。 OverlayHost の overlay と、 Layout が直に置く lazy の画面 (= DeckHost) が使う。

import { Component } from 'react'
import { tRaw } from '../i18n/t.js'

export default class LazyBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }
  static getDerivedStateFromError() { return { hasError: true } }
  componentDidCatch(error, info) { console.error('[LazyBoundary]', error, info) }
  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.6)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 9999,
        }}>
          <div style={{
            background: '#1a1a1a',
            color: '#ccc',
            padding: '20px 24px',
            borderRadius: 8,
            border: '1px solid #444',
            maxWidth: 320,
            textAlign: 'center',
            fontSize: 13,
            lineHeight: 1.5,
          }}>
            <p style={{ margin: '0 0 14px' }}>{tRaw('overlay.load_failed')}</p>
            <div style={{ display: 'flex', gap: 8, justifyContent: 'center' }}>
              <button
                type="button"
                onClick={() => this.setState({ hasError: false })}
                style={{
                  padding: '6px 14px',
                  background: '#2a2a2a',
                  color: '#ccc',
                  border: '1px solid #444',
                  borderRadius: 4,
                  cursor: 'pointer',
                  fontSize: 13,
                }}
              >{tRaw('common.close')}</button>
              <button
                type="button"
                onClick={() => window.location.reload()}
                style={{
                  padding: '6px 14px',
                  background: '#3a5a8c',
                  color: '#fff',
                  border: '1px solid #4a6a9c',
                  borderRadius: 4,
                  cursor: 'pointer',
                  fontSize: 13,
                }}
              >↺ {tRaw('overlay.app_update')}</button>
            </div>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
