import { Link } from 'react-router-dom'

// Shown at the top of every step page so the user always knows where they are
// in the loop and what comes next.
const STEPS = ['Notes', 'Tutor', 'Quiz', 'Progress']

export default function StepHeader({ step, title, subtitle }: { step: number; title: string; subtitle: string }) {
  return (
    <div className="step-header">
      <div className="crumbs">
        {STEPS.map((s, i) => (
          <span key={s} className={i + 1 === step ? 'crumb on' : i + 1 < step ? 'crumb past' : 'crumb'}>
            {i + 1}. {s}
          </span>
        ))}
      </div>
      <h1>
        <span className="step-badge">Step {step}</span> {title}
      </h1>
      <p className="muted">{subtitle}</p>
    </div>
  )
}

export function NextStep({ to, label, hint }: { to: string; label: string; hint?: string }) {
  return (
    <div className="next-step">
      {hint && <span className="muted">{hint}</span>}
      <Link className="button" to={to}>
        {label} →
      </Link>
    </div>
  )
}
