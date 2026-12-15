import {
  BookOpenText,
  CalendarDays,
  Clock3,
  Download,
  FlaskConical,
  Handshake,
  Lightbulb,
  MapPin,
  Rocket,
  Send,
  Sparkles,
  Upload,
  UserRoundSearch,
} from 'lucide-react';

import { REGISTRATION } from '@/lib/dashboard';
import { LAB_BROCHURE_TEMPLATE_HREF } from '@/lib/lab-lounge';
import { POSTER_SESSION_SLOT } from '@/lib/poster-session';
import { LinkButton, buttonClasses } from '@/ui/Button';
import { SectionHeading } from '@/ui/SectionHeading';

const VENUE_HREF = 'https://maps.app.goo.gl/A24SRLUYxWioobQw6';
const CONTACT_HREF = 'https://t.me/wss_info';
const BROCHURE_UPLOAD_HREF = '/dashboard/lab-lounge';

function BrochureTemplateLink({ hero = false }: { hero?: boolean }) {
  return (
    <a
      href={LAB_BROCHURE_TEMPLATE_HREF}
      className={`${hero ? buttonClasses('outline-light', 'lg') : buttonClasses('outline')} max-w-full`}
    >
      <Download aria-hidden className="size-4 shrink-0" />
      <span className="py-2 whitespace-normal">LaTeX brochure template</span>
    </a>
  );
}

const BROCHURE = [
  { title: 'About the lab', text: 'Who they are and what drives their research.', Icon: FlaskConical },
  { title: 'Research topics', text: 'The problems and areas the lab works on.', Icon: BookOpenText },
  { title: 'Flagship projects', text: 'The work the lab is best known for.', Icon: Sparkles },
  { title: 'Recent projects', text: 'What the lab has started lately.', Icon: Rocket },
  { title: 'Ways to collaborate', text: 'Open positions and how to get involved.', Icon: Handshake },
];

export function LabLoungeDetails() {
  return (
    <>
      <header className="bg-ink-deep text-white edge-bottom [&_:focus-visible]:outline-white">
        <div className="mx-auto grid max-w-300 items-center gap-9 px-4 pt-[calc(var(--navbar-height)+2.5rem)] pb-[calc(var(--edge-size)+2.5rem)] md:px-6 lg:grid-cols-[3fr_2fr] lg:gap-12 lg:pt-[calc(var(--navbar-height)+4rem)]">
          <div>
            <p className="text-sm font-bold tracking-[0.16em] text-brand-muted uppercase">11th Winter Seminar Series</p>
            <h1 className="mt-3 text-5xl leading-none font-extrabold tracking-[-0.045em] sm:text-6xl xl:text-7xl">
              Lab Lounge
            </h1>
            <p className="mt-5 text-xl font-bold text-brand-soft">A window into the world of research.</p>
            <p className="mt-3 max-w-xl text-lg leading-relaxed text-white/80">
              Meet research labs in one place. Pick up their brochures, talk with their members, ask your questions and
              find the lab that matches your interests.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              {REGISTRATION.labBrochureVisible && (
                <LinkButton href={BROCHURE_UPLOAD_HREF} variant="light" size="lg">
                  <Upload aria-hidden className="size-4" />
                  Upload your lab’s brochure
                </LinkButton>
              )}
              <BrochureTemplateLink hero />
            </div>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/8 p-5 sm:p-6">
            <p className="text-sm font-bold tracking-[0.16em] text-brand-muted uppercase">At every lab’s stand</p>
            <ul role="list" className="mt-4 space-y-3">
              <li className="flex gap-3">
                <BookOpenText aria-hidden className="mt-0.5 size-5 shrink-0 text-brand-soft" />
                <span>A brochure of the lab’s research, projects and openings</span>
              </li>
              <li className="flex gap-3">
                <UserRoundSearch aria-hidden className="mt-0.5 size-5 shrink-0 text-brand-soft" />
                <span>Senior lab members to talk to, wherever the lab can send them</span>
              </li>
            </ul>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-300 px-4 md:px-6">
        <dl className="grid gap-5 border-b border-line py-7 sm:grid-cols-2 lg:grid-cols-3">
          <div className="grid grid-cols-[auto_1fr] gap-x-3">
            <CalendarDays aria-hidden className="row-span-2 size-5 text-brand-strong" />
            <dt className="text-sm font-bold text-muted">Date</dt>
            <dd className="mt-1 font-bold">
              <time dateTime={POSTER_SESSION_SLOT.date}>{POSTER_SESSION_SLOT.dateLabel}</time>
              <span className="block text-sm font-medium text-muted">{POSTER_SESSION_SLOT.persianDate}</span>
            </dd>
          </div>
          <div className="grid grid-cols-[auto_1fr] gap-x-3">
            <Clock3 aria-hidden className="row-span-2 size-5 text-brand-strong" />
            <dt className="text-sm font-bold text-muted">Time</dt>
            <dd className="mt-1 font-bold">
              {POSTER_SESSION_SLOT.hours}
              <span className="block text-sm font-medium text-muted">Alongside the poster session</span>
            </dd>
          </div>
          <div className="grid grid-cols-[auto_1fr] gap-x-3">
            <MapPin aria-hidden className="row-span-2 size-5 text-brand-strong" />
            <dt className="text-sm font-bold text-muted">Venue</dt>
            <dd>
              <a
                href={VENUE_HREF}
                className="inline-flex min-h-11 flex-col justify-center font-bold text-brand-strong underline underline-offset-4"
              >
                Computer Engineering faculty
                <span className="text-sm font-medium text-muted">Sharif University of Technology</span>
              </a>
            </dd>
          </div>
        </dl>

        <section
          aria-labelledby="lab-lounge-format"
          className="grid items-start gap-5 border-b border-line py-12 md:grid-cols-[2fr_3fr] md:gap-12 md:py-16"
        >
          <SectionHeading id="lab-lounge-format" title="From Lab Talks to Lab Lounge" />
          <div className="space-y-4 text-lg leading-relaxed text-muted [&_strong]:text-ink">
            <p>
              In past editions, labs presented themselves on stage in <strong>Lab Talks</strong>. This year we made it a
              conversation. The Lab Lounge is an <strong>in-person, interactive space</strong> where you can walk from
              lab to lab, ask questions, get information and make connections.
            </p>
            <p>
              <strong>Every participating lab</strong> brings a brochure, and many send a senior member to meet you in
              person.
            </p>
          </div>
        </section>

        <section aria-labelledby="lab-brochure" className="border-b border-line py-12 md:py-16">
          <SectionHeading
            id="lab-brochure"
            title="What’s in each brochure"
            lead="Each lab sums up its work so you can compare them at a glance."
          />
          <ul role="list" className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {BROCHURE.map(({ title, text, Icon }) => (
              <li key={title} className="rounded-2xl border border-line bg-canvas p-5">
                <Icon aria-hidden className="size-6 text-brand-strong" />
                <h3 className="mt-3 text-lg font-extrabold">{title}</h3>
                <p className="mt-2 leading-relaxed text-muted">{text}</p>
              </li>
            ))}
          </ul>
          <div className="mt-6">
            <BrochureTemplateLink />
          </div>
        </section>

        <div className="grid gap-10 py-12 md:grid-cols-2 md:gap-12 md:py-16">
          <section aria-labelledby="lab-lounge-students">
            <Lightbulb aria-hidden className="size-7 text-brand-strong" />
            <h2 id="lab-lounge-students" className="mt-3 text-3xl font-extrabold tracking-tight">
              For students and researchers
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted">
              Find out what research is happening around you and which labs work on the topics you care about. If you
              are thinking about getting into research, this is your way in: meet the people, ask what it takes, and
              leave with a contact.
            </p>
          </section>
          <section aria-labelledby="lab-lounge-labs">
            <FlaskConical aria-hidden className="size-7 text-brand-strong" />
            <h2 id="lab-lounge-labs" className="mt-3 text-3xl font-extrabold tracking-tight">
              For labs
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted">
              Most WSS participants study at Sharif, and many are master’s and PhD students. Whether your lab is new or
              starting new projects, the Lab Lounge is where you can introduce it and find students to join your work.
            </p>
          </section>
        </div>

        <section
          aria-labelledby="lab-lounge-contact"
          className="mb-12 flex flex-wrap items-center justify-between gap-4 border-t border-line pt-8 md:mb-16"
        >
          <div>
            <h2 id="lab-lounge-contact" className="text-2xl font-extrabold tracking-tight">
              Is your lab joining?
            </h2>
            <p className="mt-2 text-muted">
              {REGISTRATION.labBrochureVisible
                ? 'Upload your lab’s brochure from your dashboard, or ask the WSS team about a stand for your lab.'
                : 'Ask the WSS team about a stand for your lab.'}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            {REGISTRATION.labBrochureVisible && (
              <LinkButton href={BROCHURE_UPLOAD_HREF}>
                <Upload aria-hidden className="size-4" />
                Upload your brochure
              </LinkButton>
            )}
            <a href={CONTACT_HREF} className={buttonClasses('outline')}>
              <Send aria-hidden className="size-4" />
              @wss_info on Telegram
            </a>
          </div>
        </section>
      </div>
    </>
  );
}
