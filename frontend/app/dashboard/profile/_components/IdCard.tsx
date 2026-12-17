import { Logo } from '@/components/brand/Logo';
import { CopyButton } from '@/components/dashboard/CopyButton';
import type { IdCard as Card } from '@/types/participant.type';

interface Props {
  card: Card;
  /** `11th WSS` */
  editionLabel: string;
}

/** The in-person participant's ID, laid out like their badge: the edition, their name, and the ID set large. */
export function IdCard({ card, editionLabel }: Props) {
  return (
    <section
      aria-labelledby="id-card-title"
      className="relative isolate overflow-hidden rounded-3xl bg-ink-deep p-5 text-white md:p-8 [&_:focus-visible]:outline-white"
    >
      <div
        aria-hidden
        className="spine absolute inset-y-0 right-6 -z-10 text-white/10 [--spine-width:4rem] md:right-12 md:[--spine-width:6rem]"
      />

      <header className="flex items-center gap-3">
        <Logo className="h-8 w-auto shrink-0 text-brand-muted" />
        <div>
          <h2 id="id-card-title" className="text-sm font-bold tracking-wide uppercase">
            Participant ID card
          </h2>
          <p className="text-sm text-white/65">{editionLabel} · In person</p>
        </div>
      </header>

      {card.name !== '' && (
        <p className="mt-8 text-2xl font-extrabold tracking-tight break-words md:text-3xl">{card.name}</p>
      )}

      <div className="mt-6 flex flex-wrap items-end justify-between gap-4">
        <dl>
          <dt className="text-xs font-bold tracking-wide text-white/65 uppercase">ID</dt>
          <dd className="mt-1 font-mono text-3xl font-extrabold tracking-[0.12em] md:text-4xl">{card.participantId}</dd>
        </dl>
        <CopyButton value={card.participantId} label="Copy ID" />
      </div>
    </section>
  );
}
