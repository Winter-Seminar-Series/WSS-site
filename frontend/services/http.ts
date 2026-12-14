import { headers as requestHeaders } from 'next/headers';

import { getAccessToken } from '@/services/session';

/*
 * The only way out to the Django API. Server-side only: the API origin and the session tokens never reach the
 * browser — client components call Server Actions, which call `api/`, which calls this.
 */

const API_ORIGIN = process.env.API_ORIGIN ?? 'http://localhost:8000';
export const API_BASE_URL = `${API_ORIGIN}/api`;

/** Public content changes a few times a day at most; 15 minutes keeps pages static without going stale for long. */
export const PUBLIC_REVALIDATE_SECONDS = 900;

/**
 * Temporarily off: public GETs skip Next's data cache and are fetched on every render. A `no-store` fetch makes
 * the route dynamic, so the public pages lose their ISR cache too until this is `true` again.
 */
const PUBLIC_DATA_CACHE = false;

/**
 * The visitor's X-Forwarded-For, as nginx set it (it appends the client address, resolved from the CDN's
 * X-Forwarded-For, see nginx.conf), forwarded unchanged: the API trusts exactly this one hop (NUM_PROXIES=1).
 */
async function forwardedFor(): Promise<Record<string, string>> {
  try {
    const forwarded = (await requestHeaders()).get('x-forwarded-for');
    return forwarded ? { 'X-Forwarded-For': forwarded } : {};
  } catch {
    // Outside a request (e.g. a background task): nothing to forward.
    return {};
  }
}

export interface ApiErrorDetail {
  attr: string | null;
  detail: string;
  code: string | null;
}

export class HttpError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly errors: ApiErrorDetail[];

  constructor(status: number, message: string, code: string | null = null, errors: ApiErrorDetail[] = []) {
    super(message);
    this.name = 'HttpError';
    this.status = status;
    this.code = code;
    this.errors = errors;
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  /** Attach the signed-in participant's access token. Authenticated requests are never cached. */
  auth?: boolean;
  /** Bypass the public-content cache for live data such as registration prices and capacity. */
  cache?: 'no-store';
  /** Cache tags for public GETs, so a Server Action or webhook can `revalidateTag` them. */
  tags?: string[];
}

/** drf-standardized-errors: `{ type, errors: [{ code, detail, attr }] }`; some views answer with a bare string. */
async function readError(response: Response): Promise<HttpError> {
  const fallback = response.statusText || `Request failed with status ${response.status}`;
  try {
    const body: unknown = await response.json();
    if (typeof body === 'string') return new HttpError(response.status, body);
    if (body && typeof body === 'object' && 'errors' in body && Array.isArray(body.errors)) {
      const errors: ApiErrorDetail[] = [];
      for (const item of body.errors) {
        if (!item || typeof item !== 'object' || !('detail' in item) || typeof item.detail !== 'string') continue;
        errors.push({
          detail: item.detail,
          code: 'code' in item && typeof item.code === 'string' ? item.code : null,
          attr: 'attr' in item && typeof item.attr === 'string' ? item.attr : null,
        });
      }
      return new HttpError(response.status, errors[0]?.detail ?? fallback, errors[0]?.code ?? null, errors);
    }
  } catch {
    // Non-JSON body (HTML error page from a proxy, empty 404…).
  }
  return new HttpError(response.status, fallback);
}

async function request<T>(
  path: string,
  { method = 'GET', body, auth = false, cache, tags }: RequestOptions,
): Promise<T> {
  const isForm = body instanceof FormData;
  const headers: Record<string, string> = { Accept: 'application/json' };
  // fetch sets the multipart boundary itself for FormData.
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json';
  if (auth) {
    const token = await getAccessToken();
    if (!token) throw new HttpError(401, 'You need to sign in first.', 'not_authenticated');
    headers.Authorization = `Bearer ${token}`;
  }

  const cacheable = PUBLIC_DATA_CACHE && method === 'GET' && !auth && cache !== 'no-store';
  if (cache === 'no-store') headers['Cache-Control'] = 'no-cache, no-store';
  // The API rate-limits sign-in, sign-up, password and payment calls per visitor. They all reach it from this server,
  // so pass on the visitor's address. Cacheable GETs never read headers: that would make public pages dynamic.
  if (!cacheable) Object.assign(headers, await forwardedFor());

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    ...(cacheable ? { next: { revalidate: PUBLIC_REVALIDATE_SECONDS, tags } } : { cache: 'no-store' }),
  });

  if (!response.ok) throw await readError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function httpGet<T>(path: string, options: Pick<RequestOptions, 'auth' | 'cache' | 'tags'> = {}): Promise<T> {
  return request<T>(path, { ...options, method: 'GET' });
}

export function httpPost<T>(path: string, body?: unknown, options: Pick<RequestOptions, 'auth'> = {}): Promise<T> {
  return request<T>(path, { ...options, method: 'POST', body });
}

export function httpPut<T>(path: string, body?: unknown, options: Pick<RequestOptions, 'auth'> = {}): Promise<T> {
  return request<T>(path, { ...options, method: 'PUT', body });
}

export function httpPatch<T>(path: string, body?: unknown, options: Pick<RequestOptions, 'auth'> = {}): Promise<T> {
  return request<T>(path, { ...options, method: 'PATCH', body });
}

export function httpDelete<T = void>(path: string, options: Pick<RequestOptions, 'auth'> = {}): Promise<T> {
  return request<T>(path, { ...options, method: 'DELETE' });
}

export function isHttpError(error: unknown, status?: number): error is HttpError {
  return error instanceof HttpError && (status === undefined || error.status === status);
}
