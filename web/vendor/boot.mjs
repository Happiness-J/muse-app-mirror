import { NumberFlow, prefersReducedMotion } from "./number-flow.bundle.mjs";
import { animate } from "./motion-mini.bundle.mjs";

window.MuseNumberFlow = {
  NumberFlow: NumberFlow,
  prefersReducedMotion: prefersReducedMotion
};
window.MuseMotion = { animate: animate };
window.dispatchEvent(new Event("muse-motion-ready"));
