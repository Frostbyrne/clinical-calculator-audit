#!/usr/bin/env node
// JS/npm runner for the clincalc audit (contract: ../../SPEC.md v1).
//
// Usage: node runner.mjs <cases.json> <outdir>
// Writes <outdir>/results/<lib>.json and <outdir>/provenance.json.
//
// Packages are loaded from $CLINCALC_JS_PREFIX/node_modules (default /tmp/clincalc-runJS),
// installed with exact versions by run.sh. Library outputs are NEVER post-processed:
// values are taken verbatim from the library's return value. Where a library only returns a
// display string (clixa-core, ceddcozum), the leading number is parsed with parseFloat and
// nothing else is done to it. Unit conversions applied on the INPUT side are listed in
// provenance.json (there are currently none: every mapped function takes canonical units).

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const PREFIX = process.env.CLINCALC_JS_PREFIX || '/tmp/clincalc-runJS';
const NM = path.join(PREFIX, 'node_modules');
const req = createRequire(path.join(PREFIX, 'package.json'));

const [, , casesPath, outDir] = process.argv;
if (!casesPath || !outDir) {
  console.error('usage: node runner.mjs <cases.json> <outdir>');
  process.exit(2);
}
const cases = JSON.parse(fs.readFileSync(casesPath, 'utf8'));
if (!Array.isArray(cases)) throw new Error('cases.json must be a JSON list');

const pkgVersion = (name) =>
  JSON.parse(fs.readFileSync(path.join(NM, name, 'package.json'), 'utf8')).version;
const imp = (rel) => import(pathToFileURL(path.join(NM, rel)).href);

// Weekly downloads from https://api.npmjs.org/downloads/point/last-week/<pkg>,
// period 2026-11-30..2026-12-06, fetched 2026-12-07 (static: the runner does no network I/O).
const DOWNLOADS = {
  medcalc: 25,
  '@precisa-saude/calculadoras-clinicas': 50,
  'clixa-core': 16,
  ceddcozum: 243, // + 147/week for the 'childmetrics' alias package, which only re-exports ceddcozum
  'periop-calculators': 21,
  '@oath-md/oath-mcp': 782,
};

const sexMF = (s) => {
  if (s !== 'M' && s !== 'F') throw new Error(`sex must be "M" or "F", got ${JSON.stringify(s)}`);
  return s;
};
const sexLower = (s) => sexMF(s).toLowerCase(); // 'm' | 'f'
const sexWord = (s) => (sexMF(s) === 'M' ? 'male' : 'female');

// Parse the leading number of a display string such as "60 mL/min/1.73 m²" or "+8.0".
function leadingNumber(str) {
  if (typeof str !== 'string') throw new Error(`expected display string, got ${typeof str}`);
  const m = str.match(/^\s*([+-]?\d+(?:\.\d+)?)/);
  if (!m) throw new Error(`no leading number in display string ${JSON.stringify(str)}`);
  return parseFloat(m[1]);
}

// ---------------------------------------------------------------- adapters
async function buildAdapters() {
  const A = [];

  // ---- medcalc (blikblum) ----
  {
    const m = await imp('medcalc/index.js');
    A.push({
      lib: 'medcalc',
      pkg: 'medcalc',
      calcs: {
        egfr_ckdepi2021: {
          function: "import { ckdEpi } from 'medcalc'; ckdEpi({ creat, gender, age })",
          args: { creat: 'scr_mgdl (mg/dL, as-is)', gender: "sex ('M'|'F'; any value other than 'M' is treated as female)", age: 'age' },
          conversions: 'none',
          output: 'return value (number). Library rounds to 0.1 internally: Math.round(result*10)/10. Returns undefined on invalid input.',
          fn: (i) => m.ckdEpi({ creat: i.scr_mgdl, gender: sexMF(i.sex), age: i.age }),
        },
      },
    });
  }

  // ---- @precisa-saude/calculadoras-clinicas ----
  {
    const m = await imp('@precisa-saude/calculadoras-clinicas/dist/index.js');
    const ix = m.indices;
    A.push({
      lib: 'precisa-saude-calculadoras-clinicas',
      pkg: '@precisa-saude/calculadoras-clinicas',
      calcs: {
        egfr_ckdepi2021: {
          function: "import { indices } from '@precisa-saude/calculadoras-clinicas'; indices.calculateEGFR({ age, sex, biomarkers: { Creatinine } })",
          args: { age: 'age', sex: "sex ('M'|'F'; anything other than 'F' is male)", 'biomarkers.Creatinine': 'scr_mgdl (mg/dL, as-is; JSDoc says mg/dL)' },
          conversions: 'none',
          output: 'return value (unrounded number, or null on invalid input)',
          fn: (i) => ix.calculateEGFR({ age: i.age, sex: sexMF(i.sex), biomarkers: { Creatinine: i.scr_mgdl } }),
        },
        fib4: {
          function: "indices.calculateFIB4({ age, biomarkers: { AST, ALT, Platelets } })",
          args: { age: 'age', 'biomarkers.AST': 'ast_ul', 'biomarkers.ALT': 'alt_ul', 'biomarkers.Platelets': 'platelets_1e9l (10^9/L)' },
          conversions: 'none',
          output: 'return value (unrounded number, or null)',
          fn: (i) => ix.calculateFIB4({ age: i.age, biomarkers: { AST: i.ast_ul, ALT: i.alt_ul, Platelets: i.platelets_1e9l } }),
        },
        bmi: {
          function: "computeDerivedBiomarkers([{ code: 'TotalMass', value: weight_kg }], { userContext: { heightCm } }).find(b => b.code === 'BMI').value",
          args: { 'TotalMass.value': 'weight_kg', 'userContext.heightCm': 'height_cm' },
          conversions: 'none',
          output: "the 'BMI' entry's value. Library applies parseFloat(raw.toPrecision(10)). The library skips BMI (no entry) when heightCm is outside [50, 250]; reported as ERR.",
          fn: (i) => {
            const out = m.computeDerivedBiomarkers([{ code: 'TotalMass', value: i.weight_kg }], { userContext: { heightCm: i.height_cm } });
            const b = out.find((x) => x.code === 'BMI');
            if (!b) throw new Error('library returned no BMI entry');
            return b.value;
          },
        },
      },
    });
  }

  // ---- clixa-core ----
  {
    const m = await imp('clixa-core/dist/index.js');
    const row = (tool, inputs, label) => {
      const r = m.runTool(tool, inputs);
      if (!r.ok) throw new Error(r.error);
      const found = r.result.rows.find(([l]) => l === label);
      if (!found) throw new Error(`row ${JSON.stringify(label)} not found`);
      return leadingNumber(found[1]);
    };
    const note = 'clixa-core returns only display strings; value = parseFloat of the leading number of the named result row (no other processing).';
    A.push({
      lib: 'clixa-core',
      pkg: 'clixa-core',
      calcs: {
        bmi: {
          function: "runTool('bmi', { wt, ht }).result.rows['BMI']",
          args: { wt: 'weight_kg', ht: 'height_cm' }, conversions: 'none',
          output: `${note} Display rounded to 1 dp (toFixed(1)). Validation: wt 0.5-400, ht 30-250.`,
          fn: (i) => row('bmi', { wt: i.weight_kg, ht: i.height_cm }, 'BMI'),
        },
        ibw_devine: {
          function: "runTool('ibw', { sex, ht }).result.rows['Ideal body weight']",
          args: { sex: "sex -> 'm'|'f'", ht: 'height_cm' }, conversions: 'none (library divides cm by 2.54 itself)',
          output: `${note} Display rounded to 1 dp. Below 60 in the value is still reported (extrapolated, may go below base). Validation: ht 120-230.`,
          fn: (i) => row('ibw', { sex: sexLower(i.sex), ht: i.height_cm }, 'Ideal body weight'),
        },
        bsa_mosteller: {
          function: "runTool('bsa', { wt, ht }).result.rows['Body surface area']",
          args: { wt: 'weight_kg', ht: 'height_cm' }, conversions: 'none',
          output: `${note} Tool is Mosteller (sqrt(ht*wt/3600)). Display rounded to 2 dp.`,
          fn: (i) => row('bsa', { wt: i.weight_kg, ht: i.height_cm }, 'Body surface area'),
        },
        crcl_cg: {
          function: "runTool('crcl', { sex, age, wt, cr }).result.rows['Creatinine clearance']",
          args: { sex: "sex -> 'm'|'f'", age: 'age', wt: 'weight_kg', cr: 'scr_mgdl (mg/dL base unit)' }, conversions: 'none',
          output: `${note} Display rounded to 1 dp. Validation: age 18-110, wt 20-300, cr 0.1-25.`,
          fn: (i) => row('crcl', { sex: sexLower(i.sex), age: i.age, wt: i.weight_kg, cr: i.scr_mgdl }, 'Creatinine clearance'),
        },
        egfr_ckdepi2021: {
          function: "runTool('egfr', { sex, age, cr }).result.rows['eGFR']",
          args: { sex: "sex -> 'm'|'f'", age: 'age', cr: 'scr_mgdl (mg/dL base unit)' }, conversions: 'none',
          output: `${note} Display rounded to integer (Math.round). Validation: age 18-110, cr 0.1-25.`,
          fn: (i) => row('egfr', { sex: sexLower(i.sex), age: i.age, cr: i.scr_mgdl }, 'eGFR'),
        },
        corrected_calcium: {
          function: "runTool('cca', { ca, alb }).result.rows['Corrected calcium']",
          args: { ca: 'ca_mgdl', alb: 'albumin_gdl' }, conversions: 'none',
          output: `${note} Display rounded to 1 dp. Validation: ca 2-20, alb 0.5-6.`,
          fn: (i) => row('cca', { ca: i.ca_mgdl, alb: i.albumin_gdl }, 'Corrected calcium'),
        },
        corrected_sodium_katz: {
          function: "runTool('cna', { na, glu }).result.rows['Corrected sodium']",
          args: { na: 'na_mmol', glu: 'glucose_mgdl' }, conversions: 'none',
          output: `${note} Factor 1.6 (Katz). Display rounded to 1 dp. Validation: na 100-180, glu 100-1500 (glucose < 100 -> ERR).`,
          fn: (i) => row('cna', { na: i.na_mmol, glu: i.glucose_mgdl }, 'Corrected sodium'),
        },
        meld_na: {
          function: "runTool('meldna', { bili, inr, cr, na, dial }).result.rows['MELD-Na']",
          args: { bili: 'bili_mgdl', inr: 'inr', cr: 'scr_mgdl', na: 'na_mmol', dial: 'dialysis (bool)' }, conversions: 'none',
          output: `${note} Integer MELD-Na as returned (library rounds MELD(i) to an integer before the Na step, then rounds again and clamps 6-40). Validation: bili 0.1-60, inr 0.5-15, cr 0.1-15, na 100-160.`,
          fn: (i) => row('meldna', { bili: i.bili_mgdl, inr: i.inr, cr: i.scr_mgdl, na: i.na_mmol, dial: !!i.dialysis }, 'MELD-Na'),
        },
        qtc_bazett: {
          function: "runTool('qtc', { qt, hr }).result.rows['QTc — Bazett']",
          args: { qt: 'qt_ms', hr: 'hr_bpm' }, conversions: 'none (library computes RR = 60/hr in s)',
          output: `${note} Display rounded to integer ms. Validation: qt 200-700, hr 30-220.`,
          fn: (i) => row('qtc', { qt: i.qt_ms, hr: i.hr_bpm }, 'QTc — Bazett'),
        },
        qtc_fridericia: {
          function: "runTool('qtc', { qt, hr }).result.rows['QTc — Fridericia']",
          args: { qt: 'qt_ms', hr: 'hr_bpm' }, conversions: 'none (library computes RR = 60/hr in s)',
          output: `${note} Display rounded to integer ms. Validation: qt 200-700, hr 30-220.`,
          fn: (i) => row('qtc', { qt: i.qt_ms, hr: i.hr_bpm }, 'QTc — Fridericia'),
        },
      },
    });
  }

  // ---- ceddcozum (CLI only; childmetrics is an alias) ----
  {
    const cli = path.join(NM, 'ceddcozum/dist/index.js');
    const runCli = (tool, args, label) => {
      let out;
      try {
        out = execFileSync(process.execPath, [cli, tool, '--args', JSON.stringify(args), '--format', 'json'], {
          encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 30000,
        });
      } catch (e) {
        throw new Error(`CLI failed: ${(e.stderr || e.stdout || e.message || '').toString().trim().slice(0, 200)}`);
      }
      const rows = JSON.parse(out);
      const r = rows.find((x) => x.label === label);
      if (!r) {
        const errRow = rows.find((x) => x.label === 'Error');
        throw new Error(errRow ? `${errRow.value}` : `row ${label} not found`);
      }
      return leadingNumber(r.value);
    };
    const note = "ceddcozum is a CLI (importing it runs main()); each case spawns `node ceddcozum/dist/index.js <tool> --args '<json>' --format json`. Value = parseFloat of the named row's display string.";
    const bsa = (method, label) => ({
      function: `ceddcozum bsa --args '{"weight":W,"height":H,"method":"${method}"}' --format json -> row '${label}' (calculateBSA${label})`,
      args: { weight: 'weight_kg', height: 'height_cm', method },
      conversions: 'none',
      output: `${note} Display rounded to 2 dp (toFixed(2)).`,
      fn: (i) => runCli('bsa', { weight: i.weight_kg, height: i.height_cm, method }, label),
    });
    A.push({
      lib: 'ceddcozum',
      pkg: 'ceddcozum',
      calcs: {
        bsa_mosteller: bsa('mosteller', 'Mosteller'),
        bsa_dubois: bsa('dubois', 'DuBois'),
        bsa_haycock: bsa('haycock', 'Haycock'),
        corrected_sodium_katz: {
          function: `ceddcozum corrected-sodium --args '{"sodium":Na,"glucose":G}' --format json -> row 'Corrected Na' (calculateCorrectedSodium)`,
          args: { sodium: 'na_mmol', glucose: 'glucose_mgdl' },
          conversions: 'none',
          output: `${note} Factor 1.6 (Katz). Display rounded to 1 dp (toFixed(1)).`,
          fn: (i) => runCli('corrected-sodium', { sodium: i.na_mmol, glucose: i.glucose_mgdl }, 'Corrected Na'),
        },
      },
    });
  }

  // ---- periop-calculators ----
  {
    const m = req('periop-calculators'); // CJS build dist/index.js
    A.push({
      lib: 'periop-calculators',
      pkg: 'periop-calculators',
      calcs: {
        meld_classic: {
          function: 'calculateMELDScore({ bilirubin, creatinine, inr, dialysis }).score',
          args: { bilirubin: 'bili_mgdl', creatinine: 'scr_mgdl', inr: 'inr', dialysis: 'dialysis (bool)' },
          conversions: 'none',
          output: "the 'score' field: integer (library rounds raw to 0.1, clamps 6-40, then Math.round). Library throws on bili>50, Cr>15, INR>10 (ERR).",
          fn: (i) => m.calculateMELDScore({ bilirubin: i.bili_mgdl, creatinine: i.scr_mgdl, inr: i.inr, dialysis: !!i.dialysis }).score,
        },
        bmi: {
          function: 'calculateBMI(weightKg, heightCm)',
          args: { weightKg: 'weight_kg', heightCm: 'height_cm' },
          conversions: 'none',
          output: 'return value; library rounds to 1 dp via Number(x.toFixed(1)).',
          fn: (i) => m.calculateBMI(i.weight_kg, i.height_cm),
        },
      },
    });
  }

  // ---- @oath-md/oath-mcp (engine export) ----
  {
    const m = await imp('@oath-md/oath-mcp/dist/engine/index.js');
    const val = (id, inputs, name) => {
      const r = m.run(id, inputs);
      const v = r.results.find((x) => x.name === name);
      if (!v) throw new Error(`output ${name} missing`);
      return v.value;
    };
    const note = "run(id, inputs).results[name].value via the package's '.' export (engine). Bare numbers are interpreted in the spec's canonical unit (same as ours). All outputs are rounded by the library with round-half-even.";
    A.push({
      lib: 'oath-mcp',
      pkg: '@oath-md/oath-mcp',
      calcs: {
        egfr_ckdepi2021: {
          function: "run('gfr', { creatinine, age, sex }).results['gfr']",
          args: { creatinine: 'scr_mgdl (bare number = mg/dL)', age: 'age (must be an integer, 18-120, else InputError)', sex: "sex -> 'male'|'female'" },
          conversions: 'none', output: `${note} 2 dp.`,
          fn: (i) => val('gfr', { creatinine: i.scr_mgdl, age: i.age, sex: sexWord(i.sex) }, 'gfr'),
        },
        crcl_cg: {
          function: "run('creatinine_clearance', { age, weight_kg, creatinine, sex }).results['creatinine_clearance']",
          args: { age: 'age (integer 18-120)', weight_kg: 'weight_kg', creatinine: 'scr_mgdl', sex: "sex -> 'male'|'female'" },
          conversions: 'none', output: `${note} 1 dp.`,
          fn: (i) => val('creatinine_clearance', { age: i.age, weight_kg: i.weight_kg, creatinine: i.scr_mgdl, sex: sexWord(i.sex) }, 'creatinine_clearance'),
        },
        bsa_mosteller: {
          function: "run('bsa', { weight_kg, height_cm }).results['bsa']",
          args: { weight_kg: 'weight_kg', height_cm: 'height_cm' }, conversions: 'none', output: `${note} 2 dp.`,
          fn: (i) => val('bsa', { weight_kg: i.weight_kg, height_cm: i.height_cm }, 'bsa'),
        },
        bsa_dubois: {
          function: "run('bsa_dubois', { height_cm, weight_kg }).results['bsa']",
          args: { height_cm: 'height_cm', weight_kg: 'weight_kg' }, conversions: 'none', output: `${note} 2 dp.`,
          fn: (i) => val('bsa_dubois', { height_cm: i.height_cm, weight_kg: i.weight_kg }, 'bsa'),
        },
        bmi: {
          function: "run('bmi', { weight_kg, height_cm }).results['bmi']",
          args: { weight_kg: 'weight_kg', height_cm: 'height_cm' }, conversions: 'none', output: `${note} 2 dp.`,
          fn: (i) => val('bmi', { weight_kg: i.weight_kg, height_cm: i.height_cm }, 'bmi'),
        },
        ibw_devine: {
          function: "run('ibw', { height_cm, sex }).results['ibw']",
          args: { height_cm: 'height_cm (hard limit >= 152.4, i.e. 60 in)', sex: "sex -> 'male'|'female'" },
          conversions: 'none (library divides by 2.54)', output: `${note} 1 dp.`,
          fn: (i) => val('ibw', { height_cm: i.height_cm, sex: sexWord(i.sex) }, 'ibw'),
        },
        corrected_calcium: {
          function: "run('corrected_calcium', { calcium, albumin }).results['corrected_calcium']",
          args: { calcium: 'ca_mgdl (bare number = mg/dL)', albumin: 'albumin_gdl (bare number = g/dL)' },
          conversions: 'none', output: `${note} 1 dp.`,
          fn: (i) => val('corrected_calcium', { calcium: i.ca_mgdl, albumin: i.albumin_gdl }, 'corrected_calcium'),
        },
        fib4: {
          function: "run('fib4', { age, ast, alt, platelet_count, assessment_context: 'stable_ambulatory' }).results['fib4_score']",
          args: { age: 'age (integer >= 18)', ast: 'ast_ul', alt: 'alt_ul', platelet_count: 'platelets_1e9l', assessment_context: "constant 'stable_ambulatory' (required enum; affects only the screen interpretation, not the score)" },
          conversions: 'none', output: `${note} 2 dp.`,
          fn: (i) => val('fib4', { age: i.age, ast: i.ast_ul, alt: i.alt_ul, platelet_count: i.platelets_1e9l, assessment_context: 'stable_ambulatory' }, 'fib4_score'),
        },
        meld3: {
          function: "run('meld', { creatinine, bilirubin, inr, sodium, albumin, age_at_registration: 40, sex, dialysis }).results['meld']",
          args: { creatinine: 'scr_mgdl', bilirubin: 'bili_mgdl', inr: 'inr', sodium: 'na_mmol', albumin: 'albumin_gdl', age_at_registration: 'constant 40 (required by library; >=18 selects the adult formula with the 1.33 female term, which is what SPEC meld3 describes)', sex: "sex -> 'male'|'female'", dialysis: 'dialysis (bool)' },
          conversions: 'none', output: `${note} Integer, clamped 6-40 by the engine.`,
          fn: (i) => val('meld', { creatinine: i.scr_mgdl, bilirubin: i.bili_mgdl, inr: i.inr, sodium: i.na_mmol, albumin: i.albumin_gdl, age_at_registration: 40, sex: sexWord(i.sex), dialysis: !!i.dialysis }, 'meld'),
        },
      },
    });
  }

  return A;
}

// ---------------------------------------------------------------- main
function toResult(v) {
  if (v === undefined) return 'ERR:library returned undefined';
  if (v === null) return 'ERR:library returned null';
  if (typeof v !== 'number') return `ERR:non-numeric value ${JSON.stringify(v)}`;
  if (!Number.isFinite(v)) return `ERR:non-finite value ${String(v)}`;
  return v;
}

const adapters = await buildAdapters();
fs.mkdirSync(path.join(outDir, 'results'), { recursive: true });
const provenance = {
  _meta: {
    runner: 'runners/js/runner.mjs',
    node: process.version,
    package_prefix: PREFIX,
    downloads_source: 'api.npmjs.org last-week 2026-11-30..2026-12-06',
    na_meaning: "'NA' = this library does not provide (or we did not map) that calculator id",
  },
};

for (const a of adapters) {
  const res = {};
  for (const c of cases) {
    const spec = a.calcs[c.calc];
    if (!spec) { res[String(c.id)] = 'NA'; continue; }
    try {
      res[String(c.id)] = toResult(spec.fn(c.inputs || {}));
    } catch (e) {
      res[String(c.id)] = `ERR:${(e && e.message ? e.message : String(e)).replace(/\s+/g, ' ').slice(0, 300)}`;
    }
  }
  fs.writeFileSync(path.join(outDir, 'results', `${a.lib}.json`), JSON.stringify(res, null, 1) + '\n');
  provenance[a.lib] = {
    package: a.pkg,
    version: pkgVersion(a.pkg),
    weekly_downloads: DOWNLOADS[a.pkg],
    calcs: Object.fromEntries(Object.entries(a.calcs).map(([id, s]) => [id, {
      function: s.function, args: s.args, conversions: s.conversions, output: s.output,
    }])),
  };
  const n = Object.values(res).filter((v) => v !== 'NA').length;
  const nerr = Object.values(res).filter((v) => typeof v === 'string' && v.startsWith('ERR')).length;
  console.error(`${a.lib}@${provenance[a.lib].version}: ${n} cases evaluated (${nerr} ERR)`);
}
fs.writeFileSync(path.join(outDir, 'provenance.json'), JSON.stringify(provenance, null, 1) + '\n');
