import { useMemo, useState } from 'react'

import { compare, versions } from './demo'

import Signals from './Signals'

import {
  Summary,
  Timeline,
  Results
} from './Overview'

import {
  Investigator,
  Report
} from './Investigation'


export default function DemoApp({ page, go }) {

  // Software versions

  const [base, setBase] = useState('v1.0')

  const [next, setNext] = useState('v2.0')


  // Selected test and signal

  const [selected, setSelected] = useState('AEB_001')

  const [signal, setSignal] = useState('vehicle_speed')


  // Search and filtering

  const [filter, setFilter] = useState('All')

  const [query, setQuery] = useState('')


  // Demo conversation history

  const [chats, setChats] = useState({})


  // Generate comparison results

  const rows = useMemo(

    () => compare(base, next),

    [base, next]

  )


  const row = rows.find(
    item => item.id === selected
  ) ?? rows[0]


  if (!row) {

    return (

      <p role="alert">

        No demo tests found. Check src/demo.js.

      </p>

    )
  }


  // Unique conversation for each test

  const key = [
    base,
    next,
    row.id
  ].join('/')


  function investigate(id) {

    setSelected(id)

    go('Investigator')

  }


  return (

    <main className="shell">


      {/* Demo navigation */}

      <div className="heading">

        <h1>
          Demo · {page}
        </h1>


        <div className="flex flex-wrap gap-2">

          {[
            'Overview',
            'Signals',
            'Investigator',
            'Report'
          ].map(name => (

            <button

              key={name}

              className={
                page === name
                  ? 'primary'
                  : 'secondary'
              }

              onClick={() =>
                page !== name && go(name)
              }

            >

              {name}

            </button>

          ))}

        </div>

      </div>


      {/* Demo information */}

      <p className="notice">

        Synthetic AEB tests. Demo answers use built-in
        rules. Your uploads and API credits are not used.

      </p>


      {/* Software release selection */}

      <div className="mb-5 flex flex-wrap gap-3">

        {[

          ['Baseline', base, setBase, next],

          ['Candidate', next, setNext, base]

        ].map(([label, value, change, other]) => (

          <label
            className="select-wrap pl-2"
            key={label}
          >

            {label}

            <select

              aria-label={label}

              value={value}

              style={{
                appearance: 'auto',
                paddingRight: 8
              }}

              onChange={e =>
                change(e.target.value)
              }

            >

              {versions.map(version => (

                <option
                  key={version}
                  disabled={version === other}
                >

                  {version}

                </option>

              ))}

            </select>

          </label>

        ))}


        {/* Test selection */}

        <label className="select-wrap pl-2">

          Test

          <select

            aria-label="Demo test"

            value={row.id}

            style={{
              appearance: 'auto',
              paddingRight: 8
            }}

            onChange={e =>
              setSelected(e.target.value)
            }

          >

            {rows.map(item => (

              <option key={item.id}>

                {item.id}

              </option>

            ))}

          </select>

        </label>

      </div>


      {/* =====================================
          Overview dashboard
          ===================================== */}

      {page === 'Overview' && (

        <>

          <Summary

            rows={rows}

            filter={filter}

            setFilter={setFilter}

          />


          <div className="middle">

            <Signals

              row={row}

              signal={signal}

              setSignal={setSignal}

              expand={() => go('Signals')}

            />


            <Timeline

              row={row}

              investigate={() =>
                investigate(row.id)
              }

            />

          </div>


          <Results

            rows={rows}

            selected={selected}

            filter={filter}

            setFilter={setFilter}

            query={query}

            setQuery={setQuery}

            investigate={investigate}

            select={id => {

              setSelected(id)

              window.scrollTo(0, 0)

            }}

          />

        </>

      )}


      {/* =====================================
          Signal explorer
          ===================================== */}

      {page === 'Signals' && (

        <Signals

          row={row}

          signal={signal}

          setSignal={setSignal}

        />

      )}


      {/* =====================================
          Demo investigator
          ===================================== */}

      {page === 'Investigator' && (

        <Investigator

          key={key}

          row={row}

          history={chats[key] ?? []}

          update={turns =>

            setChats(previous => ({

              ...previous,

              [key]: turns

            }))

          }

          openReport={() => go('Report')}

        />

      )}


      {/* =====================================
          Demo report
          ===================================== */}

      {page === 'Report' && (

        <Report row={row} />

      )}

    </main>

  )
}