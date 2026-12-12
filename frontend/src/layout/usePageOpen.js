// 入力欄の上の残りを全部使う頁 (= 頁として開く拡張、 Deck の画面) が開いているか。 開いている間、 メッセージの一覧と端末は
// その場所を譲る (= 入力欄は残る)。 ChatPanel と TerminalPane が同じ判定を読むよう、 判定はここ 1 か所に置く。

import { useSyncExternalStore } from 'react'
import { usePageExtensionOpen } from '../features/extensions/useExtensions.js'
import { subscribe as subscribeUi, getSnapshot as getUiSnapshot } from '../state/ui.js'

const getDeckOpen = () => !!getUiSnapshot().overlays.deck

export function usePageOpen() {
  const extensionPageOpen = usePageExtensionOpen()
  const deckOpen = useSyncExternalStore(subscribeUi, getDeckOpen)
  return extensionPageOpen || deckOpen
}
