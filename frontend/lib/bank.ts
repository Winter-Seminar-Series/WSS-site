import { toLatinDigits } from '@/lib/digits';

/*
 * Iranian bank details for refunds the organisers pay by hand. Mirrors the API's payment/validators.py, so a typo is
 * caught while typing instead of after a round trip; the API checks again.
 */

const clean = (value: string): string =>
  toLatinDigits(value)
    .replace(/[\s-]+/g, '')
    .toUpperCase();

function luhnValid(number: string): boolean {
  let total = 0;
  [...number].reverse().forEach((char, index) => {
    let digit = Number(char);
    if (index % 2) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    total += digit;
  });
  return total % 10 === 0;
}

/** ISO 7064 mod 97, a digit at a time: the 30-digit number does not fit in a double. */
function ibanValid(iban: string): boolean {
  const rearranged = iban.slice(4) + iban.slice(0, 4);
  let remainder = 0;
  for (const char of rearranged) {
    for (const digit of String(parseInt(char, 36))) remainder = (remainder * 10 + Number(digit)) % 97;
  }
  return remainder === 1;
}

/** A 16-digit card number with a valid check digit, or null. */
export function normalizeCardNumber(value: string): string | null {
  const digits = clean(value);
  return /^[0-9]{16}$/.test(digits) && luhnValid(digits) ? digits : null;
}

/** `IR` and 24 digits with valid check digits, or null. The `IR` may be left out. */
export function normalizeIban(value: string): string | null {
  let iban = clean(value);
  if (/^[0-9]{24}$/.test(iban)) iban = `IR${iban}`;
  return /^IR[0-9]{24}$/.test(iban) && ibanValid(iban) ? iban : null;
}

/** Only digits, at most `max`, grouped in fours as printed on cards: `6037 9975 …`. */
export function groupDigits(value: string, max: number): string {
  return clean(value)
    .replace(/[^0-9]/g, '')
    .slice(0, max)
    .replace(/(.{4})(?=.)/g, '$1 ');
}

export const CARD_DIGITS = 16;
/** A Sheba is `IR` and 24 digits; the field shows the `IR` itself. */
export const IBAN_DIGITS = 24;

// The first six digits of a card name its bank; shown under the field so a participant notices a card they did not mean.
const CARD_BANKS: Record<string, string> = {
  '603799': 'Bank Melli',
  '589210': 'Bank Sepah',
  '627648': 'Export Development Bank',
  '627961': 'Bank of Industry and Mine',
  '603770': 'Bank Keshavarzi',
  '628023': 'Bank Maskan',
  '627760': 'Post Bank',
  '502908': 'Tose’e Ta’avon Bank',
  '627412': 'EN Bank',
  '622106': 'Parsian Bank',
  '639194': 'Parsian Bank',
  '502229': 'Bank Pasargad',
  '639347': 'Bank Pasargad',
  '627488': 'Karafarin Bank',
  '621986': 'Saman Bank',
  '639346': 'Sina Bank',
  '639607': 'Sarmayeh Bank',
  '636214': 'Ayandeh Bank',
  '502806': 'Bank Shahr',
  '502938': 'Day Bank',
  '603769': 'Bank Saderat',
  '610433': 'Bank Mellat',
  '991975': 'Bank Mellat',
  '627353': 'Tejarat Bank',
  '585983': 'Tejarat Bank',
  '589463': 'Refah Bank',
  '505785': 'Iran Zamin Bank',
  '504172': 'Resalat Bank',
  '606373': 'Mehr Iran Bank',
  '505416': 'Tourism Bank',
  '507677': 'Noor Credit Institution',
  '636795': 'Central Bank',
  '628157': 'Tose’e Credit Institution',
  '505801': 'Kowsar Credit Institution',
  '606256': 'Melal Credit Institution',
  '639599': 'Ghavamin Bank',
};

/** The bank a card number (complete or not) belongs to, once its first six digits are typed. */
export function cardBank(value: string): string | null {
  const digits = clean(value);
  return digits.length >= 6 ? (CARD_BANKS[digits.slice(0, 6)] ?? null) : null;
}
