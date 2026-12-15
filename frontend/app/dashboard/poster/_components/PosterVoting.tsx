'use client';

import { ExternalLink, FileImage, Vote } from 'lucide-react';
import { useActionState, useState } from 'react';

import { savePosterVotesAction } from '@/actions/dashboard.actions';
import { formatDateTime } from '@/lib/dates';
import type { FormState } from '@/lib/form';
import type { AcceptedPoster, PosterBallot } from '@/types/participant.type';
import { Alert } from '@/ui/Alert';
import { LinkButton, buttonClasses } from '@/ui/Button';
import { EmptyPanel, Panel } from '@/ui/Panel';
import { SubmitButton } from '@/ui/SubmitButton';
import { ValidatedForm } from '@/ui/ValidatedForm';

interface Props {
  posters: AcceptedPoster[];
  ballot: PosterBallot;
}

const INITIAL_STATE: FormState = {};

function windowNote({ status, opensAt, closesAt }: PosterBallot): string {
  if (status === 'upcoming' && opensAt) return `Voting opens on ${formatDateTime(opensAt)}.`;
  if (status === 'open' && closesAt) return `Voting closes on ${formatDateTime(closesAt)}.`;
  if (status === 'closed') return 'Voting has closed. The winners are announced at the closing ceremony.';
  return 'Voting has not opened yet.';
}

export function PosterVoting({ posters, ballot }: Props) {
  const [state, formAction] = useActionState(savePosterVotesAction, INITIAL_STATE);
  const [selected, setSelected] = useState<number[]>(ballot.posters);
  const editable = ballot.canVote && ballot.status === 'open';
  const full = selected.length >= ballot.maxVotes;

  const toggle = (id: number, checked: boolean) =>
    setSelected((current) => (checked ? [...current, id] : current.filter((value) => value !== id)));

  if (posters.length === 0) {
    return (
      <EmptyPanel
        Icon={FileImage}
        title="No posters to show yet"
        action={<LinkButton href="/poster-session">About the poster session</LinkButton>}
      >
        The accepted posters appear here once the review is over.
      </EmptyPanel>
    );
  }

  return (
    <Panel
      id="poster-vote"
      title="Audience Choice"
      description={`Look through the accepted posters and vote for the ${ballot.maxVotes} you like best. Each vote counts the same. ${windowNote(ballot)}`}
    >
      <ValidatedForm state={state} action={formAction} className="flex flex-col gap-5">
        {!ballot.canVote && (
          <Alert tone="warning">
            Only participants registered to attend in person can vote. You can still look through the posters.
          </Alert>
        )}

        <ul role="list" className="grid gap-3 sm:grid-cols-2">
          {posters.map((poster, index) => {
            const checked = selected.includes(poster.id);
            const inputId = `poster-vote-${poster.id}`;
            // Posters sent before titles existed have none until the organisers fill it in.
            const name = poster.title === '' ? `Poster ${index + 1}` : poster.title;
            return (
              <li
                key={poster.id}
                className={`flex flex-col gap-3 rounded-2xl p-4 ring-1 transition-colors ${
                  checked ? 'bg-brand-soft/60 ring-brand' : 'bg-canvas ring-line-soft'
                }`}
              >
                <div className="flex items-start gap-3">
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-surface text-sm font-extrabold text-brand-strong ring-1 ring-line-soft">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <h3 className="font-bold break-words text-ink">{name}</h3>
                    <p className="text-sm break-words text-muted">{poster.authorName}</p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {/* A route handler, not the signed URL itself: that expires while the page stays open. */}
                  <a
                    href={`/dashboard/poster/file/${poster.id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonClasses('outline', 'sm')}
                  >
                    <ExternalLink className="size-4" aria-hidden />
                    View poster
                    <span className="sr-only">
                      {' '}
                      “{name}” by {poster.authorName} (opens in a new tab)
                    </span>
                  </a>
                  {editable ? (
                    <label
                      htmlFor={inputId}
                      className={`flex min-h-11 items-center gap-2 rounded-full border px-4 text-sm font-semibold transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand pointer-fine:min-h-9 ${
                        checked
                          ? 'cursor-pointer border-brand bg-brand text-white'
                          : full
                            ? 'cursor-not-allowed border-line bg-surface text-muted opacity-60'
                            : 'cursor-pointer border-line bg-surface text-ink hover:border-brand-muted'
                      }`}
                    >
                      <input
                        id={inputId}
                        type="checkbox"
                        name="posters"
                        value={poster.id}
                        checked={checked}
                        disabled={!checked && full}
                        onChange={(event) => toggle(poster.id, event.target.checked)}
                        className="size-4 accent-current"
                      />
                      {checked ? 'Voted' : 'Vote'}
                      <span className="sr-only"> for “{name}”</span>
                    </label>
                  ) : (
                    ballot.posters.includes(poster.id) && (
                      <span className="flex min-h-11 items-center gap-2 rounded-full bg-brand px-4 text-sm font-semibold text-white pointer-fine:min-h-9">
                        <Vote className="size-4" aria-hidden />
                        Your vote
                      </span>
                    )
                  )}
                </div>
              </li>
            );
          })}
        </ul>

        {state.error && <Alert tone="error">{state.error}</Alert>}
        {state.success && <Alert tone="success">{state.success}</Alert>}

        {editable && (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[0.9375rem] font-semibold text-muted" aria-live="polite">
              {selected.length} of {ballot.maxVotes} chosen
            </p>
            <SubmitButton size="md" className="w-full sm:w-auto">
              <Vote className="size-4" aria-hidden />
              Save my votes
            </SubmitButton>
          </div>
        )}
      </ValidatedForm>
    </Panel>
  );
}
