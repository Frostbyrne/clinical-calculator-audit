#!/usr/bin/env node
// JS/npm runner for the clincalc audit (contract: ../../SPEC.md v1 + "v2 additions").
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

// v2: thresholds the RUNNER applies where a library only accepts a pre-thresholded boolean or a
// category (clixa-core curb65/hasbled/chadsvasc age band, oath-mcp chadsvasc age_group and child_pugh
// lab categories). For those inputs the library is tested only on its summation; provenance lists
// them under runner_derived_inputs so the comparison can tell them apart.
const curb65Flags = (i) => ({
  c: !!i.confusion,
  u: i.bun_mgdl > 19, // SPEC: BUN > 19 mg/dL
  r: i.rr >= 30,
  b: i.sbp < 90 || i.dbp <= 60,
  a: i.age >= 65,
});
const CURB65_DERIVED = { u: 'bun_mgdl > 19', r: 'rr >= 30', b: 'sbp < 90 || dbp <= 60', a: 'age >= 65' };
const chadsAgeBand = (age) => (age >= 75 ? 2 : age >= 65 ? 1 : 0);
const hasbledElderly = (age) => age > 65; // SPEC: elderly = age > 65
const cpBili = (x) => (x < 2 ? 1 : x <= 3 ? 2 : 3);
const cpAlb = (x) => (x > 3.5 ? 1 : x >= 2.8 ? 2 : 3);
const cpInr = (x) => (x < 1.7 ? 1 : x <= 2.3 ? 2 : 3);
const pick = (map, v, what) => {
  if (!(v in map)) throw new Error(`unknown ${what} ${JSON.stringify(v)}`);
  return map[v];
};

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
        apri: {
          function: 'indices.calculateAPRI({ biomarkers: { AST, Platelets } })',
          args: { 'biomarkers.AST': 'ast_ul', 'biomarkers.Platelets': 'platelets_1e9l (10^9/L)', ast_uln_ul: 'NOT PASSED: the library has no ULN input' },
          conversions: 'none',
          output: 'return value (unrounded number, or null if AST/platelets missing or platelets <= 0). Source: (AST / astULN) * 100 / platelets with astULN hard-coded to 40 U/L, so the case\'s ast_uln_ul is ignored; results differ from SPEC whenever ast_uln_ul != 40.',
          fn: (i) => ix.calculateAPRI({ biomarkers: { AST: i.ast_ul, Platelets: i.platelets_1e9l } }),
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
        // ---- v2 ----
        anion_gap: {
          function: "runTool('ag', { na, cl, hco }).result.rows['Anion gap']",
          args: { na: 'na_mmol', cl: 'cl_mmol', hco: 'hco3_mmol', alb: 'not passed (optional; only adds an albumin-corrected row)' }, conversions: 'none',
          output: `${note} Na - (Cl + HCO3). Display rounded to 1 dp (toFixed(1)). Validation: na 100-180, cl 60-140, hco 2-50.`,
          fn: (i) => row('ag', { na: i.na_mmol, cl: i.cl_mmol, hco: i.hco3_mmol }, 'Anion gap'),
        },
        serum_osmolality: {
          function: "runTool('osm', { na, glu, bun }).result.rows['Calculated osmolality']",
          args: { na: 'na_mmol', glu: 'glucose_mgdl', bun: 'bun_mgdl' }, conversions: 'none',
          output: `${note} 2*Na + glu/18 + BUN/2.8. Display rounded to 1 dp. Validation: na 100-180, glu 20-1500, bun 1-200 (BUN 0 -> ERR).`,
          fn: (i) => row('osm', { na: i.na_mmol, glu: i.glucose_mgdl, bun: i.bun_mgdl }, 'Calculated osmolality'),
        },
        cha2ds2_vasc: {
          function: "runTool('chadsvasc', { c, h, age, d, s, v, f }).result.rows['Score']",
          args: { c: 'chf', h: 'htn', age: "age band '0'|'1'|'2' computed by the runner", d: 'diabetes', s: 'stroke_tia', v: 'vascular', f: "sex === 'F'" }, conversions: 'none',
          runner_derived_inputs: { age: "age >= 75 -> '2', age >= 65 -> '1', else '0' (the library takes only the band)" },
          output: `${note} Row 'Score' is "<s> / 9"; leading integer taken. Library sums c+h+age band+d+2*s+v+f.`,
          fn: (i) => row('chadsvasc', { c: !!i.chf, h: !!i.htn, age: String(chadsAgeBand(i.age)), d: !!i.diabetes, s: !!i.stroke_tia, v: !!i.vascular, f: sexMF(i.sex) === 'F' }, 'Score'),
        },
        has_bled: {
          function: "runTool('hasbled', { h, a1, a2, s, b, l, e, d1, d2 }).result.rows['Score']",
          args: { h: 'htn_uncontrolled', a1: 'abnormal_renal', a2: 'abnormal_liver', s: 'stroke', b: 'bleeding', l: 'labile_inr', e: 'age > 65 (runner)', d1: 'drugs', d2: 'alcohol' }, conversions: 'none',
          runner_derived_inputs: { e: 'age > 65 (SPEC v2)' },
          output: `${note} Row 'Score' is "<s> / 9"; leading integer taken. Library counts true checkboxes.`,
          fn: (i) => row('hasbled', { h: !!i.htn_uncontrolled, a1: !!i.abnormal_renal, a2: !!i.abnormal_liver, s: !!i.stroke, b: !!i.bleeding, l: !!i.labile_inr, e: hasbledElderly(i.age), d1: !!i.drugs, d2: !!i.alcohol }, 'Score'),
        },
        curb65: {
          function: "runTool('curb65', { c, u, r, b, a }).result.rows['Score']",
          args: { c: 'confusion', u: 'bun_mgdl > 19 (runner)', r: 'rr >= 30 (runner)', b: 'sbp < 90 || dbp <= 60 (runner)', a: 'age >= 65 (runner)' }, conversions: 'none',
          runner_derived_inputs: CURB65_DERIVED,
          output: `${note} Row 'Score' is "<s> / 5"; leading integer taken. Library only counts true checkboxes; every threshold is applied by the runner.`,
          fn: (i) => row('curb65', curb65Flags(i), 'Score'),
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
        // ---- v2 ----
        serum_osmolality: {
          function: `ceddcozum osmolality --args '{"mode":"serum","sodium":Na,"glucose":G,"bun":B}' --format json -> row 'Serum Osmolality' (calculateSerumOsmolality)`,
          args: { mode: 'serum', sodium: 'na_mmol', glucose: 'glucose_mgdl', bun: 'bun_mgdl' },
          conversions: 'none',
          output: `${note} 2*Na + glucose/18 + BUN/2.8, rounded to 1 dp (Math.round(x*10)/10, then toFixed(1)). Validation uses truthiness: glucose 0 or BUN 0 makes the tool return a 'Note' row instead of a value (reported as ERR with the note text).`,
          fn: (i) => {
            try {
              return runCli('osmolality', { mode: 'serum', sodium: i.na_mmol, glucose: i.glucose_mgdl, bun: i.bun_mgdl }, 'Serum Osmolality');
            } catch (e) {
              // On invalid input this tool emits a single {label:'Note'} row rather than 'Error'.
              if (/row Serum Osmolality not found/.test(e.message)) {
                const out = execFileSync(process.execPath, [cli, 'osmolality', '--args', JSON.stringify({ mode: 'serum', sodium: i.na_mmol, glucose: i.glucose_mgdl, bun: i.bun_mgdl }), '--format', 'json'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 30000 });
                const n = JSON.parse(out).find((x) => x.label === 'Note');
                if (n) throw new Error(`library note: ${n.value}`);
              }
              throw e;
            }
          },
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
        // ---- v2 ----
        anion_gap: {
          function: "run('anion_gap', { sodium, chloride, bicarbonate }).results['anion_gap']",
          args: { sodium: 'na_mmol (bare number = mEq/L)', chloride: 'cl_mmol', bicarbonate: 'hco3_mmol', albumin: 'not passed (optional; omitting it suppresses only the corrected outputs)' },
          conversions: 'none', output: `${note} Na - (Cl + HCO3), 1 dp. Hard limits: Na 80-200, Cl 50-150, HCO3 1-60.`,
          fn: (i) => val('anion_gap', { sodium: i.na_mmol, chloride: i.cl_mmol, bicarbonate: i.hco3_mmol }, 'anion_gap'),
        },
        cha2ds2_vasc: {
          function: "run('chadsvasc', { age_group, sex, chf, hypertension, stroke_history, vascular_disease, diabetes }).results['score']",
          args: { age_group: "'under_65'|'age_65_74'|'age_75_plus' computed by the runner", sex: "sex -> 'male'|'female'", chf: 'chf', hypertension: 'htn', stroke_history: 'stroke_tia', vascular_disease: 'vascular', diabetes: 'diabetes' },
          runner_derived_inputs: { age_group: "age >= 75 -> 'age_75_plus', age >= 65 -> 'age_65_74', else 'under_65' (the engine takes only the band)" },
          conversions: 'none', output: `${note} Integer. Points come from specs/chadsvasc.yaml (enum points + boolean truePoints, stroke 2).`,
          fn: (i) => val('chadsvasc', { age_group: ['under_65', 'age_65_74', 'age_75_plus'][chadsAgeBand(i.age)], sex: sexWord(i.sex), chf: !!i.chf, hypertension: !!i.htn, stroke_history: !!i.stroke_tia, vascular_disease: !!i.vascular, diabetes: !!i.diabetes }, 'score'),
        },
        child_pugh: {
          function: "run('child_pugh', { bilirubin_category, albumin_category, inr_category, ascites, encephalopathy }).results['score']",
          args: { bilirubin_category: "bili_mgdl -> 'low'|'moderate'|'high' (runner)", albumin_category: "albumin_gdl -> 'high'|'moderate'|'low' (runner)", inr_category: "inr -> 'low'|'moderate'|'high' (runner)", ascites: "none|mild|moderate-severe -> 'none'|'mild'|'moderate'", encephalopathy: "none|grade1-2|grade3-4 -> 'none'|'mild'|'severe'" },
          runner_derived_inputs: { bilirubin_category: '<2 low, 2-3 moderate, >3 high', albumin_category: '>3.5 high, 2.8-3.5 moderate, <2.8 low', inr_category: '<1.7 low, 1.7-2.3 moderate, >2.3 high' },
          conversions: 'none', output: `${note} Integer 5-15. The engine takes only categories (no lab values), so lab thresholds are the runner's; points come from specs/child_pugh.yaml.`,
          fn: (i) => {
            const b = cpBili(i.bili_mgdl); const a = cpAlb(i.albumin_gdl); const n = cpInr(i.inr);
            return val('child_pugh', {
              bilirubin_category: ['low', 'moderate', 'high'][b - 1],
              albumin_category: ['high', 'moderate', 'low'][a - 1],
              inr_category: ['low', 'moderate', 'high'][n - 1],
              ascites: pick({ none: 'none', mild: 'mild', 'moderate-severe': 'moderate' }, i.ascites, 'ascites'),
              encephalopathy: pick({ none: 'none', 'grade1-2': 'mild', 'grade3-4': 'severe' }, i.encephalopathy, 'encephalopathy'),
            }, 'score');
          },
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
      runner_derived_inputs: s.runner_derived_inputs, // v2 only; undefined (omitted from JSON) elsewhere
    }])),
  };
  const n = Object.values(res).filter((v) => v !== 'NA').length;
  const nerr = Object.values(res).filter((v) => typeof v === 'string' && v.startsWith('ERR')).length;
  console.error(`${a.lib}@${provenance[a.lib].version}: ${n} cases evaluated (${nerr} ERR)`);
}
fs.writeFileSync(path.join(outDir, 'provenance.json'), JSON.stringify(provenance, null, 1) + '\n');
