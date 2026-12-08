import { SpeakerPhoto } from '@/components/events/SpeakerPhoto';
import type { StreamSpeaker } from '@/types/participant.type';
import { PersonPhoto } from '@/ui/PersonPhoto';

interface FacesProps {
  speakers: StreamSpeaker[];
  size: number;
  /** Matches the background, so badges and overlapping faces read as cut out of it. */
  ringClassName?: string;
}

const MAX_FACES = 3;

/** One presenter: their photo with their organization's logo. Several: overlapping faces, then a count. */
export function StreamFaces({ speakers, size, ringClassName = 'ring-surface' }: FacesProps) {
  const [first] = speakers;
  if (!first) return null;

  if (speakers.length === 1) {
    return <SpeakerPhoto speaker={first} size={size} className="rounded-2xl" ringClassName={ringClassName} />;
  }

  const small = Math.round(size * 0.72);
  const hidden = speakers.length - MAX_FACES;
  return (
    <div className="flex shrink-0 -space-x-3 self-start">
      {speakers.slice(0, MAX_FACES).map((speaker) => (
        <PersonPhoto
          key={speaker.key}
          src={speaker.image}
          blur={speaker.imageBlur}
          name={speaker.name}
          size={small}
          className={`rounded-full ring-2 ${ringClassName}`}
        />
      ))}
      {hidden > 0 && (
        <span
          className={`flex items-center justify-center rounded-full bg-brand-soft text-xs font-bold text-brand-strong ring-2 ${ringClassName}`}
          style={{ width: small, height: small }}
          aria-label={`and ${hidden} more`}
        >
          +{hidden}
        </span>
      )}
    </div>
  );
}

interface NamesProps {
  speakers: StreamSpeaker[];
  /** `dark` for text on the dark on-air panel. */
  tone?: 'light' | 'dark';
}

/** A single presenter gets their role and organization; a panel lists names, with organizations, one per line. */
export function StreamSpeakerNames({ speakers, tone = 'light' }: NamesProps) {
  const [first] = speakers;
  if (!first) return null;
  const name = tone === 'dark' ? 'text-white' : 'text-ink';
  const detail = tone === 'dark' ? 'text-white/65' : 'text-muted';
  const organization = tone === 'dark' ? 'text-brand-muted' : 'text-brand-strong';

  if (speakers.length === 1) {
    return (
      <p className="text-sm leading-snug">
        <span className={`font-semibold ${name}`}>{first.name}</span>
        {first.role && <span className={`line-clamp-1 block ${detail}`}>{first.role}</span>}
        {first.organization && (
          <span className={`line-clamp-1 block font-semibold ${organization}`}>{first.organization}</span>
        )}
      </p>
    );
  }

  return (
    <ul className="flex flex-col gap-0.5 text-sm leading-snug">
      {speakers.map((speaker) => (
        <li key={speaker.key} className="line-clamp-1">
          <span className={`font-semibold ${name}`}>{speaker.name}</span>
          {speaker.organization && <span className={detail}>, {speaker.organization}</span>}
        </li>
      ))}
    </ul>
  );
}
