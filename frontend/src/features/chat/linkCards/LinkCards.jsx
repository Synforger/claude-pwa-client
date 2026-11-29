// The link cards under the bubble of a reply. Used for the agent's replies by features/chat/MessageItem.jsx. A card is
// made of the text of the link and its domain only: nothing is asked of the linked page (no request, no picture).
import { memo } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import WebLink from '../WebLink.jsx'
import { useT } from '../../../i18n/t.js'
import { linkCards } from './linkCards.js'
import './LinkCards.css'

// Without a form a web link can be written in, the Markdown is not parsed.
const MAY_HOLD_LINK = /https?:\/\/|www\./i

// Replaces the tree of the reply by one element of cards (the links are picked from the same reading of the Markdown
// that draws the reply).
function remarkLinkCards() {
  return (tree) => {
    const found = linkCards(tree)
    tree.children = found.cards.length === 0
      ? []
      : [{ type: 'linkCards', data: { hName: 'link-cards', hProperties: found }, children: [] }]
  }
}

function LinkCardList({ node }) {
  const t = useT()
  const { cards, moreCount } = node.properties
  return (
    <div className="link-cards" data-testid="link-cards">
      {cards.map((card) => (
        <WebLink key={card.url} href={card.url} className="link-card" data-testid="link-card">
          {card.title && <span className="link-card-title">{card.title}</span>}
          <span className="link-card-domain">{card.domain}</span>
        </WebLink>
      ))}
      {moreCount > 0 && <div className="link-cards-more">{t('chat.links_more', { n: moreCount })}</div>}
    </div>
  )
}

const PLUGINS = [remarkGfm, remarkLinkCards]
const COMPONENTS = { 'link-cards': LinkCardList }

function LinkCards({ text }) {
  if (!MAY_HOLD_LINK.test(text)) return null
  return <ReactMarkdown remarkPlugins={PLUGINS} components={COMPONENTS}>{text}</ReactMarkdown>
}

export default memo(LinkCards)
