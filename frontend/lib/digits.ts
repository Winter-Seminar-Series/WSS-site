const PERSIAN_DIGITS = '۰۱۲۳۴۵۶۷۸۹';
const ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩';

/** Persian/Arabic keyboards type their own digits; the API only accepts Latin ones. */
export function toLatinDigits(value: string): string {
  return value
    .replace(/[۰-۹]/g, (digit) => String(PERSIAN_DIGITS.indexOf(digit)))
    .replace(/[٠-٩]/g, (digit) => String(ARABIC_DIGITS.indexOf(digit)));
}

// Whole Toman: amounts arrive in Rial, and a tenth of a Toman is noise next to any real price.
const priceFormatter = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });

export function formatToman(amount: number): string {
  return `${priceFormatter.format(amount)} Toman`;
}
