/* ---- mounting the Home dashboard into the page ---------------------------
 * The adults landing view (#hpanel / #hbody), the study-plan card that floats
 * above it (#hplan), and the plan engine that builds that card are TypeScript
 * now (web/app/src/home). The panel markup, ids, classes, CSS and storage
 * keys are unchanged; the Python blocks are gone.
 *
 * The page still reaches Home through the old bridge, installed here exactly
 * once: window.Home (init, open, openChat, refresh, start, behindGate) and
 * window.StudyPlan (the engine, whose deviceKey the level-check submit still
 * calls). Home lands itself the way the page landed it: init() after the
 * bundle runs, and the dashboard opens when the shell is ready.
 *
 * The doors into the page arrive through the home ports, resolved lazily in
 * webapp.py, because the modules behind them (Panels, Path, Pronunciation,
 * Grammar, Stories, Weekly, Level) mount around the same bundle.
 */
import { createHome, type HomeApi } from './Home';
import { createStudyPlan, type StudyPlanApi } from './studyPlan';
import type { HomePorts } from './types';

export type { HomeApi, StudyPlanApi };

export interface HomeSectionApi {
  home: HomeApi;
  studyPlan: StudyPlanApi;
}

export function mountHome(
  win: Window,
  ports: HomePorts,
  masteryApi: () => import('../review/mastery').MasteryApi | undefined,
): HomeSectionApi {
  const studyPlan = createStudyPlan({
    read: (key) => {
      try { return window.localStorage.getItem(key); } catch { return null; }
    },
    write: (key, value) => {
      try { window.localStorage.setItem(key, value); } catch { /* private mode */ }
    },
    remove: (key) => {
      try { window.localStorage.removeItem(key); } catch { /* private mode */ }
    },
  });
  const home = createHome(ports, studyPlan, masteryApi);

  const w = win as unknown as {
    Home?: HomeApi;
    StudyPlan?: StudyPlanApi;
  };
  w.Home = home;
  w.StudyPlan = studyPlan;

  home.init();
  return { home, studyPlan };
}
