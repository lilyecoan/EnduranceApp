/** What an athlete can train for. Race keys match the backend's race types. */
export type HeroKind = "triathlon" | "run" | "gym" | "mobility" | "general";
export type GoalOption = { id: string; label: string; race: boolean; multisport?: boolean; hero: HeroKind; tagline?: string };

export const GOALS: GoalOption[] = [
  { id: "sprint", label: "Sprint triathlon", race: true, multisport: true, hero: "triathlon" },
  { id: "olympic", label: "Olympic triathlon", race: true, multisport: true, hero: "triathlon" },
  { id: "half_iron", label: "IRONMAN 70.3 / half", race: true, multisport: true, hero: "triathlon" },
  { id: "full_iron", label: "IRONMAN / full", race: true, multisport: true, hero: "triathlon" },
  { id: "five_k", label: "5K", race: true, hero: "run" },
  { id: "ten_k", label: "10K", race: true, hero: "run" },
  { id: "half_marathon", label: "Half marathon", race: true, hero: "run" },
  { id: "marathon", label: "Marathon", race: true, hero: "run" },
  { id: "ultramarathon", label: "Ultramarathon", race: true, hero: "run" },
  { id: "other", label: "Other race", race: true, hero: "general" },
  { id: "gym", label: "Gym / strength plan", race: false, hero: "gym",
    tagline: "Strength sessions built around your recovery and health notes." },
  { id: "mobility", label: "Mobility", race: false, hero: "mobility",
    tagline: "Short, personalized routines that respect your injuries and conditions." },
  { id: "general", label: "General fitness", race: false, hero: "general",
    tagline: "A balanced week of cardio, strength and mobility." },
];

export const goalLabel = (id: string | null | undefined) => GOALS.find((g) => g.id === id)?.label ?? id ?? "";
export const isMultisport = (id: string | null | undefined) => !!GOALS.find((g) => g.id === id)?.multisport;
export const goalOption = (id: string | null | undefined) => GOALS.find((g) => g.id === id);

/**
 * Hero photos (AI-generated with ChatGPT) in public/. `position` is the CSS
 * object-position that keeps the subject in frame when a portrait photo is
 * cropped to the wide hero card.
 */
const HEROES: Record<HeroKind, { src: string; position: string }> = {
  triathlon: { src: "/figma/race-hero.png", position: "center" },
  run: { src: "/heroes/run.png", position: "center" },
  gym: { src: "/heroes/gym.jpg", position: "center 75%" },
  mobility: { src: "/heroes/mobility.jpg", position: "center 55%" },
  general: { src: "/heroes/general.jpg", position: "center 25%" },
};

export function heroImage(goalId: string | null | undefined) {
  return HEROES[goalOption(goalId)?.hero ?? "triathlon"];
}
