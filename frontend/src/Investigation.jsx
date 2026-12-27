import { useState } from 'react'
import { Sparkles, ArrowUp, Download, FileText } from 'lucide-react'
import { evidence, report, demoAnswer, download } from './demo'

export function Report({ row }) {
  return (
    <section className="panel document">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h2>
          <FileText />
          {row.id} · {row.name}
        </h2>
        <button
          className="secondary"
          onClick={() => download(row.id + '_demo.md', report(row), 'text/markdown')}
        >
          <Download />
          Download Markdown
        </button>
      </div>
      <p className="note">
        Synthetic report based on the demo verdict table, generated traces and available candidate
        events. Uploaded files are excluded.
      </p>
      {evidence(row).map(([title, text], i) => (
        <article key={title}>
          <h3>
            <span className="mono">[{i + 1}]</span> {title}
          </h3>
          <p>{text}</p>
        </article>
      ))}
    </section>
  )
}

export function Investigator({ row, history, update, openReport }) {
  const [query, setQuery] = useState('')
  function ask(text) {
    if (!text.trim()) return
    update([...history, { question: text.trim(), answer: demoAnswer(row, text) }])
    setQuery('')
  }
  return (
    <section className="panel document">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h2>
          <Sparkles />
          {row.id} · {row.name}
        </h2>
        <button className="secondary" onClick={openReport}>
          <FileText />
          View report
        </button>
      </div>
      <p className="note">
        Offline demo · Answers use fixed rules and synthetic data. Reference numbers match the
        report sections. Live AI is disconnected.
      </p>
      {history.map(({ question, answer }, i) => (
        <article key={i}>
          <h3>{question}</h3>
          <p className="whitespace-pre-line">{answer}</p>
        </article>
      ))}
      <div className="flex flex-wrap gap-2 my-5">
        {[
          'Compare verdicts',
          'When did AEB activate?',
          'Show diagnostic events',
          'Minimum TTC',
          'Next checks',
        ].map((s) => (
          <button key={s} onClick={() => ask(s)} className="secondary">
            {s}
          </button>
        ))}
      </div>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          ask(query)
        }}
      >
        <input
          className="grow min-w-0"
          aria-label="Demo question"
          placeholder="Ask about this demo test…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="primary" aria-label="Send question" disabled={!query.trim()}>
          <ArrowUp />
        </button>
      </form>
      {history.length > 0 && (
        <button className="quiet mt-5" onClick={() => update([])}>
          Clear this conversation
        </button>
      )}
    </section>
  )
}
