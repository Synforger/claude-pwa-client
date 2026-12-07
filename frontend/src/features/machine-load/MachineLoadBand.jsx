// The machine's load band: while the machine is over the load line (`narrow` or `stop`), one band under the status bar
// names the state, the 1-minute load against the line and the heaviest bundles with their owners. It only shows; a
// tap does nothing. Its place and shape are those of the storage warning beside it, with a colour for each state.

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
  const band = machineLoadBand(answer)
  if (!band) return null
  const figures = band.line != null
    ? t('machine_load.figures', { load: band.load1 ?? '?', line: band.line })
    : t('machine_load.figures_no_line', { load: band.load1 ?? '?' })
  return (
    <div className={`machine-load machine-load-${band.state}`} data-testid="machine-load-band" data-state={band.state}>
      <span className="machine-load-icon">{ICONS[band.state]}</span>
      <span className="machine-load-text">
        <span>{t(`machine_load.${band.state}`)} {figures}</span>
        {band.bundles.length > 0 ? (
          <span className="machine-load-bundles" data-testid="machine-load-bundles">
            {band.bundles.map((bundle) => bundleText(t, bundle)).join(' ・ ')}
          </span>
        ) : null}
      </span>
    </div>
  )
}

export default function MachineLoadBand() {
  const answer = useMachineLoad()
  return <MachineLoadBandView answer={answer} />
}
