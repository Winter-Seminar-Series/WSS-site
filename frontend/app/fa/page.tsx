import { ArrowLeft, CalendarDays, MapPin, Users } from 'lucide-react';
import type { Metadata } from 'next';
import Link from 'next/link';

import { Footer } from '@/components/layout/Footer';
import { Navbar } from '@/components/layout/Navbar';
import { PageBody, PageHero } from '@/components/layout/PageHero';
import { formatPersianDateRange } from '@/lib/dates';
import { editionNav } from '@/lib/edition-nav';
import { editionThemeStyle } from '@/lib/edition-theme';
import { CURRENT_EDITION, editionHref, isUpcoming } from '@/lib/editions';
import type { EditionPage } from '@/lib/editions';
import { pageMetadata } from '@/lib/metadata';
import { CONTACT, FOUNDED_YEAR, SOCIAL_LINKS, VENUE } from '@/lib/site';
import { LinkButton } from '@/ui/Button';
import { SectionHeading } from '@/ui/SectionHeading';

/*
 * The Persian landing page. Most people who look for the series search in Persian ("سمینار زمستانه شریف"), and the
 * site is English, so without this page those searches land on Telegram posts and third-party write-ups. It
 * summarises the current edition and links into the English pages; it is not a translation of the site.
 */

// Re-rendered hourly so the call to action switches from registering to the talks once the edition starts.
export const revalidate = 3600;

const TITLE = 'سری سمینارهای زمستانه شریف (WSS)';
const DESCRIPTION =
  'سری سمینارهای زمستانه (Winter Seminar Series) رویداد سالانه‌ی علوم و مهندسی کامپیوتر در دانشگاه صنعتی شریف: سمینار، میزگرد و پوستر سشن با حضور پژوهشگران برجسته‌ی ایرانی از سراسر دنیا.';

/** Persian name and one line for each page; only the pages in the current edition's menu are listed. */
const PAGES: Record<EditionPage, { title: string; description: string }> = {
  seminars: {
    title: 'سمینارها',
    description: 'ارائه‌های پژوهشی و آموزشی سخنرانان دعوت‌شده، هر روز با سخنرانان و موضوعات تازه.',
  },
  'round-tables': {
    title: 'میزگردها',
    description: 'گفت‌وگوی متخصصان درباره‌ی موضوعات روز، به زبان فارسی و همراه با پرسش‌های حاضران.',
  },
  'lab-talks': {
    title: 'لب‌تاک‌ها',
    description: 'پژوهشگران آزمایشگاه‌ها، پروژه‌های در جریان و موقعیت‌های همکاری خود را معرفی می‌کنند.',
  },
  'lab-lounge': {
    title: 'لب لانج',
    description: 'دیدار حضوری با آزمایشگاه‌های پژوهشی: موضوعات، پروژه‌ها و راه‌های پیوستن به آن‌ها.',
  },
  workshops: { title: 'کارگاه‌ها', description: 'کارگاه‌های آموزشی در کنار سمینارها.' },
  'poster-session': {
    title: 'پوستر سشن',
    description: 'پژوهش خود را ارائه کنید، از داوران بازخورد بگیرید و برای جوایز رقابت کنید.',
  },
  timeline: { title: 'جدول زمانی', description: 'برنامه‌ی کامل رویداد، ساعت به ساعت و به وقت تهران.' },
  about: { title: 'درباره‌ی ما', description: 'تاریخچه‌ی رویداد و تیم برگزارکننده.' },
  advisors: { title: 'مشاوران', description: 'اساتید و مشاوران رویداد.' },
  referral: { title: 'سفیران WSS', description: 'دوستانتان را با کد معرف خود دعوت کنید و پاداش بگیرید.' },
};

const persianNumber = new Intl.NumberFormat('fa-IR', { useGrouping: false });

export const metadata: Metadata = (() => {
  const base = pageMetadata(TITLE, DESCRIPTION, '/fa', { fullTitle: `${TITLE} | دانشگاه صنعتی شریف` });
  return {
    ...base,
    alternates: { canonical: '/fa', languages: { en: '/', fa: '/fa', 'x-default': '/' } },
    openGraph: { ...base.openGraph, locale: 'fa_IR', alternateLocale: ['en_US'] },
  };
})();

export default function PersianHomePage() {
  const edition = CURRENT_EDITION;
  const dates = formatPersianDateRange(edition.startDate, edition.endDate);
  const editionNumber = persianNumber.format(Number.parseInt(edition.slug, 10));

  return (
    <div data-edition={edition.slug} style={editionThemeStyle(edition)} className="min-h-dvh bg-surface text-ink">
      <Navbar variant="overlay" nav={editionNav(edition)} />
      <main id="main" lang="fa" dir="rtl">
        <PageHero
          context={`دوره‌ی ${editionNumber} — ${dates}`}
          title="سری سمینارهای زمستانه شریف"
          lead="رویداد سالانه‌ی علوم و مهندسی کامپیوتر در دانشگاه صنعتی شریف: سمینار، میزگرد و پوستر سشن با حضور پژوهشگران برجسته‌ی ایرانی از دانشگاه‌ها و شرکت‌های سراسر دنیا."
        >
          <div className="flex flex-col gap-3 sm:flex-row">
            {isUpcoming(edition) ? (
              <LinkButton href="/dashboard/register" variant="light" size="lg">
                ثبت‌نام در دوره‌ی {editionNumber}
                <ArrowLeft className="size-5" aria-hidden />
              </LinkButton>
            ) : (
              <LinkButton href={editionHref(edition, '/seminars')} variant="light" size="lg">
                مشاهده‌ی سمینارها
                <ArrowLeft className="size-5" aria-hidden />
              </LinkButton>
            )}
            <LinkButton href="/" variant="outline-light" size="lg" hrefLang="en" lang="en" dir="ltr">
              English version
            </LinkButton>
          </div>
        </PageHero>

        <PageBody className="flex flex-col gap-16 md:gap-20">
          <section aria-labelledby="what" className="max-w-3xl">
            <SectionHeading id="what" title="WSS چیست؟" />
            <div className="mt-6 space-y-4 text-lg leading-loose text-ink">
              <p>
                سری سمینارهای زمستانه (Winter Seminar Series یا WSS) از سال {persianNumber.format(FOUNDED_YEAR)} هر سال
                توسط انجمن علمی دانشکده‌ی مهندسی کامپیوتر دانشگاه صنعتی شریف برگزار می‌شود. در این رویداد، پژوهشگران و
                متخصصان ایرانی از دانشگاه‌ها و شرکت‌های مطرح دنیا تازه‌ترین پژوهش‌ها و تجربه‌های خود را در قالب سمینار،
                میزگرد و ارائه‌ی پوستر با دانشجویان و علاقه‌مندان در میان می‌گذارند.
              </p>
              <p>
                شعار دوره‌ی {editionNumber}: <span lang="en">{edition.tagline}</span>
              </p>
            </div>
          </section>

          <section aria-labelledby="when">
            <SectionHeading id="when" title={`دوره‌ی ${editionNumber} در یک نگاه`} />
            <dl className="mt-8 grid gap-px overflow-hidden rounded-3xl bg-line ring-1 ring-line sm:grid-cols-3">
              <div className="flex flex-col gap-2 bg-surface p-6">
                <dt className="flex items-center gap-2 text-sm font-medium text-muted">
                  <CalendarDays className="size-4" aria-hidden />
                  زمان
                </dt>
                <dd className="text-lg font-bold">{dates}</dd>
              </div>
              <div className="flex flex-col gap-2 bg-surface p-6">
                <dt className="flex items-center gap-2 text-sm font-medium text-muted">
                  <MapPin className="size-4" aria-hidden />
                  مکان
                </dt>
                <dd className="text-lg font-bold">
                  <a href={VENUE.mapUrl} className="underline-offset-4 hover:underline">
                    دانشگاه صنعتی شریف، خیابان آزادی، تهران
                  </a>
                </dd>
              </div>
              <div className="flex flex-col gap-2 bg-surface p-6">
                <dt className="flex items-center gap-2 text-sm font-medium text-muted">
                  <Users className="size-4" aria-hidden />
                  نحوه‌ی شرکت
                </dt>
                <dd className="text-lg font-bold">حضوری و مجازی</dd>
              </div>
            </dl>
          </section>

          <section aria-labelledby="programs">
            <SectionHeading id="programs" title="برنامه‌ها" lead="جزئیات هر بخش در صفحه‌ی انگلیسی آن آمده است." />
            <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {edition.nav.map((page) => (
                <li key={page}>
                  <Link
                    href={editionHref(edition, `/${page}`)}
                    hrefLang="en"
                    className="flex h-full min-h-11 flex-col gap-2 rounded-3xl bg-surface p-6 ring-1 ring-line transition-shadow duration-200 hover:ring-brand"
                  >
                    <h3 className="text-xl font-bold">{PAGES[page].title}</h3>
                    <p className="leading-relaxed text-muted">{PAGES[page].description}</p>
                  </Link>
                </li>
              ))}
            </ul>
          </section>

          <section aria-labelledby="contact" className="max-w-3xl">
            <SectionHeading id="contact" title="ارتباط با ما" />
            <p className="mt-6 text-lg leading-loose">
              پرسش‌های خود را به{' '}
              <a href={`mailto:${CONTACT.email}`} lang="en" dir="ltr" className="font-semibold underline">
                {CONTACT.email}
              </a>{' '}
              بفرستید یا اطلاعیه‌ها را در شبکه‌های اجتماعی دنبال کنید:
            </p>
            <ul className="mt-4 flex flex-wrap gap-3" lang="en" dir="ltr">
              {SOCIAL_LINKS.map((social) => (
                <li key={social.href}>
                  <LinkButton href={social.href} variant="outline" size="sm">
                    {social.label}
                  </LinkButton>
                </li>
              ))}
            </ul>
          </section>
        </PageBody>
      </main>
      <Footer edition={edition} />
    </div>
  );
}
