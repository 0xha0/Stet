// The messages of the chosen language. They come from /strings.js, which the service makes from web/locales.

import type english from "../../../src/stet/web/locales/en.json";
import { chooseLanguage } from "./api";

declare global {
  const LANG: string;
  const LANGUAGES: Record<string, string>;
  const STRINGS: Record<string, string | Record<string, string>>;
}

export type Message = keyof typeof english;

const PLURAL = new Intl.PluralRules(LANG);

/** The message of a key with its {names} filled in; a message that counts has one form per plural category of `n`. */
export function t(key: Message, values: Record<string, string | number> = {}): string {
  const message = STRINGS[key] ?? key;
  const text = typeof message === "string" ? message : (message[PLURAL.select(Number(values.n))] ?? message.other);
  return text.replace(/\{(\w+)\}/g, (whole, name) => String(values[name] ?? whole));
}

export const dots = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" · ");
export const shortTime = (ts: string | null | undefined) => (ts ?? "").slice(5, 16).replace("T", " ");

/** The choice of language holds for every page and tells the assistant what to write in. */
export async function switchLanguage(language: string): Promise<void> {
  await chooseLanguage(language);
  location.reload();
}
