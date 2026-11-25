// Player settings. Defaults are blendi's own (reference/blendi-settings.md).
import { type Binds, defaultBinds, mergeBinds } from './binds.ts';

export type Settings = {
  camera: {
    fov: number; // horizontal, at 16:9
    distance: number; // cm
    height: number; // cm
    angle: number; // degrees, negative looks down
    stiffness: number; // 0..1
    swivelSpeed: number;
    transitionSpeed: number; // 1..2
    shake: boolean;
    ballCamToggle: boolean;
    invertSwivel: boolean;
  };
  controls: {
    steeringSensitivity: number;
    aerialSensitivity: number;
    deadzone: number;
    dodgeDeadzone: number;
    vibration: boolean;
  };
  audio: { master: number; sfx: number; music: number; crowd: number };
  // resolutionScale: 0.5..1, the share of the display's pixels the game draws (the renderer multiplies its pixel ratio by it)
  // awards: which award pop-ups show ('default': shot on goal, save, epic save, goal, assist; 'all' adds clears and centres)
  // quality: 'auto' picks a tier for the PC and draws fewer pixels when frames run slow (render/autoquality.ts);
  // qualityPicked: the player chose a tier themselves (until then a stored 'high' was only the old default)
  video: { quality: 'auto' | 'low' | 'medium' | 'high'; pixelRatioCap: number; resolutionScale: number; awards: 'off' | 'default' | 'all'; qualityPicked?: boolean };
  binds: Binds; // rebindable controls (binds.ts)
};

export const defaultSettings = (): Settings => ({
  camera: {
    fov: 110, distance: 270, height: 100, angle: -3, stiffness: 0.5,
    swivelSpeed: 10, transitionSpeed: 1.5, shake: false, ballCamToggle: true, invertSwivel: true,
  },
  controls: { steeringSensitivity: 1.6, aerialSensitivity: 2.34, deadzone: 0.2, dodgeDeadzone: 0.6, vibration: true },
  audio: { master: 0.8, sfx: 1, music: 0.5, crowd: 0.7 },
  video: { quality: 'auto', pixelRatioCap: 2, resolutionScale: 1, awards: 'default' },
  binds: defaultBinds(),
});

const KEY = 'carball.settings.v1';

// What Auto learned on this PC: the tier a visit ended up needing, used as the next visit's start (render/autoquality.ts)
export type Tier = 'low' | 'medium' | 'high';
const TIER_KEY = 'carball.autoTier';
export function readAutoTier(): Tier | null {
  try {
    const v = localStorage.getItem(TIER_KEY);
    return v === 'low' || v === 'medium' || v === 'high' ? v : null;
  } catch {
    return null;
  }
}
export function writeAutoTier(t: Tier): void {
  try {
    localStorage.setItem(TIER_KEY, t);
  } catch {
    // storage unavailable
  }
}
// the tier the scene started on (the cars read it as they load)
export const liveTier: { value: Tier } = { value: 'high' };
export function loadSettings(): Settings {
  const s = defaultSettings();
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const o = JSON.parse(raw);
      Object.assign(s.camera, o.camera ?? {});
      Object.assign(s.controls, o.controls ?? {});
      Object.assign(s.audio, o.audio ?? {});
      Object.assign(s.video, o.video ?? {});
      if (!o.video?.qualityPicked) s.video.quality = 'auto';
      s.binds = mergeBinds(o.binds);
    }
  } catch {
    // storage unavailable: defaults
  }
  return s;
}
export function saveSettings(s: Settings): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    // ignore
  }
}
