import { CURRENT_EDITION, EDITIONS, PAGE_LABELS, editionHref } from '@/lib/editions';
import type { Edition } from '@/lib/editions';
import { CONTACT, FOUNDED_YEAR, SITE_DESCRIPTION, SITE_NAME, SITE_URL, SOCIAL_LINKS, VENUE } from '@/lib/site';

/*
 * https://llmstxt.org: a plain Markdown map of the site for AI assistants and agents. Built from the edition registry
 * only (no API call), so it is static and changes when an edition is added. Facts here must match what the pages say.
 */

export const dynamic = 'force-static';

function url(path: string): string {
  return `${SITE_URL}${path === '/' ? '' : path}`;
}

function pages(edition: Edition): string {
  return edition.nav.map((page) => `- [${PAGE_LABELS[page]}](${url(editionHref(edition, `/${page}`))})`).join('\n');
}

function body(): string {
  const current = CURRENT_EDITION;
  const archives = EDITIONS.filter((edition) => edition !== current);
  return `# ${SITE_NAME} (WSS)

> ${SITE_DESCRIPTION}

- Held every year since ${FOUNDED_YEAR} by the Students' Scientific Chapter of the Computer Engineering Department, ${VENUE.name}, ${VENUE.city}, ${VENUE.country}.
- Each edition has seminars and round tables; most add a poster session, lab talks or workshops. Round tables are held in Persian.
- Official website: ${SITE_URL}. Contact: ${CONTACT.email}.

## ${current.title}: ${current.dateRange}

${current.tagline}. ${VENUE.name}, ${VENUE.city}.

- [Home](${url(editionHref(current))})
${pages(current)}

## Past editions

${archives.map((edition) => `- [${edition.title}](${url(editionHref(edition))}): ${edition.dateRange}`).join('\n')}

## Social

${SOCIAL_LINKS.map((social) => `- [${social.label}](${social.href})`).join('\n')}
`;
}

export function GET(): Response {
  return new Response(body(), {
    headers: {
      'Content-Type': 'text/markdown; charset=utf-8',
      'Cache-Control': 'public, max-age=3600, stale-while-revalidate=86400',
    },
  });
}
