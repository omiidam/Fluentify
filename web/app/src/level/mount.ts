/* ---- mounting the level check into the page ------------------------------
 * The one-time placement paper #lvlpanel / #lvlbody. The panel markup, ids,
 * classes, CSS and storage keys are unchanged; the Python block is gone.
 *
 * The page still reaches the paper through the old bridge, installed here
 * exactly once: window.Level (Home's start check, the badge paint, the tile
 * hook). The badge is painted on mount so the header shows a stored result
 * before the panel is ever opened.
 *
 * The doors into the page arrive through the level ports, resolved lazily
 * in webapp.py, because the modules behind them (Path, StudyPlan, Stories,
 * Cert, Auth, ErrorLog, Slip) mount around the same bundle.
 */
import { createLevel, type LevelApi } from './Level';
import type { LevelPorts } from './types';

export type { LevelApi };

export interface LevelSectionApi {
  level: LevelApi;
}

export function mountLevel(win: Window, ports: LevelPorts): LevelSectionApi {
  const level = createLevel(ports);

  const w = win as unknown as { Level?: LevelApi };
  w.Level = level;

  level.paintBadge();
  return { level };
}
