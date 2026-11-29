// The link cards under the bubble of a reply: one row that scrolls sideways. Used for the agent's replies by
// features/chat/MessageItem.jsx. The links come from the text of the reply (linkCards.js); each card is LinkCard.jsx.
import { memo } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import LinkCard from './LinkCard.jsx'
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
      <div className="link-cards-row" data-testid="link-cards-row">
        {cards.map((card) => <LinkCard key={card.url} card={card} />)}
      </div>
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
