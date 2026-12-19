// The machine's load band: while the machine is over the load line (`narrow` or `stop`), one line under the status bar
// names the state and the load against the line; a tap opens the heaviest bundles with their owners just below it and
// a second tap folds them (the open state is not kept). Its place and colours are those of the storage warning beside it.

import { useId, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { machineLoadBand } from './machineLoadView.js'
import { useMachineLoad } from './useMachineLoad.js'
import './MachineLoadBand.css'

const ICONS = { narrow: '⚠', stop: '⛔' }

function ageText(t, age) {
  if (!age) return null
  return age.hours > 0
    ? t('machine_load.age_hours', { hours: age.hours, minutes: age.minutes })
    : t('machine_load.age_minutes', { minutes: age.minutes })
}

function bundleText(t, bundle) {
  const owner = bundle.isOutside ? t('machine_load.outside', { name: bundle.name }) : bundle.name
  const parts = [owner]
  if (bundle.cpuPercent != null) parts.push(`${bundle.cpuPercent}%`)
  const age = ageText(t, bundle.age)
  if (age) parts.push(age)
  return parts.join(' ')
}

/** The band for one answer of `GET /machine-load` (null under the line or without a fresh answer). */
export function MachineLoadBandView({ answer }) {
  const t = useT()
  const [isOpen, setIsOpen] = useState(false)
  const listId = useId()
  const band = machineLoadBand(answer)
  if (!band) return null
  const figures = band.line != null
    ? t('machine_load.figures', { cpu: band.cpu ?? '?', line: band.line })
    : t('machine_load.figures_no_line', { cpu: band.cpu ?? '?' })
  const hasBundles = band.bundles.length > 0
  const label = (
    <>
      <span className="machine-load-icon" aria-hidden="true">{ICONS[band.state]}</span>
      <span className="machine-load-text">{t(`machine_load.${band.state}`)} {figures}</span>
    </>
  )
  return (
    <div className={`machine-load machine-load-${band.state}`} data-testid="machine-load-band" data-state={band.state}
      title={t(`machine_load.${band.state}_meaning`)}>
      {hasBundles ? (
        <button type="button" className="machine-load-row machine-load-toggle" aria-expanded={isOpen}
          aria-controls={listId} onClick={() => setIsOpen((wasOpen) => !wasOpen)}>
          {label}
          <span className="machine-load-chevron" aria-hidden="true">{isOpen ? '▾' : '▸'}</span>
        </button>
      ) : (
        <div className="machine-load-row">{label}</div>
      )}
      {hasBundles && isOpen ? (
        <div className="machine-load-bundles" id={listId} data-testid="machine-load-bundles">
          {band.bundles.map((bundle) => bundleText(t, bundle)).join(' ・ ')}
        </div>
      ) : null}
    </div>
  )
}

export default function MachineLoadBand() {
  const answer = useMachineLoad()
  return <MachineLoadBandView answer={answer} />
}
