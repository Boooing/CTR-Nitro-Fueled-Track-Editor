// ---- Essayer la piste (2026-11-30) : un kart conduit au clavier ou a la manette sur la collision de la piste ----------
// La conduite du jeu est dans son executable : on l'imite avec SES reglages, releves dans les fichiers du jeu :
//   LooseData/DrivingArchetypes.igz (update.pak) : vitesse maxi, accelerations, virage, derapage, 3 turbos de derapage
//     (minimum / maximum selon la jauge), pour chaque style de conduite (ARCH ci-dessous, copie telle quelle) ;
//   looseData/systemData.igz : turbos de temps en l'air (CKartAirTimeBoostData, 2,5 s maxi) ;
//   <piste>_ModeRRace.igz : turbo des boosters (CKartBoostData : +700, montee 0,3 s, palier 0,15 s, descente 0,3 s) ;
//   BaseKart_CharacterData.igz : sphere du kart (rayon 60, centre a 63), reapparition (1,2 s, depose a 400) ;
//   <piste>.igz : CKartCameraSettings (178 a 320 derriere le kart), CKartCamera (champ 75 / 1,59 rad).
// Ce qui n'est pas dans les fichiers (pesanteur, masse du kart pour le saut, forme exacte des courbes) est regle a l'oeil.
// Unites : celles du jeu et de l'editeur (positions), unites par seconde (vitesses), secondes.

// styles de conduite du jeu (CDrivingArchetypeData) : Beginner = acceleration, IntermediateA = equilibre,
// IntermediateB = virage, Advanced = vitesse, AdvancedB = derapage
export const ARCH = {"Advanced":{"vmax":2425.0,"vboost":4050.7,"slide":0.78,"acc":1.702,"coast":3.437,"brake":1.535,"rev":880.0,"revAcc":1.3,"turn":{"max":70.98,"acc":800.0,"curve":0.03544},"turnBrake":{"max":180.0,"acc":1920.0,"curve":0.00787},"turnRev":{"max":79.0,"acc":480.0,"curve":0.03544},"turnAir":{"max":78.0,"acc":550.0,"curve":0.03544},"turnHop":{"max":78.0,"acc":550.0,"curve":0.03544},"combined":{"ratio":0.51},"jump":84400.0,"drift":{"minRatio":0.42,"stick":0.85,"fill":1.001,"avail":0.534,"offset":30.0,"offIn":0.901,"offOut":1.4,"maxTime":2.002,"traj":{"startToMid":0.303,"midToEnd":1.7,"mid":[0.16,0.62,0.25],"end":[0.15,0.62,0.12]},"boosts":[{"min":{"speed":421.0,"boostInDuration":0.1,"boostSustainDuration":0.2,"boostOutDuration":0.2},"max":{"speed":451.0,"boostInDuration":0.334,"boostSustainDuration":1.435,"boostOutDuration":0.634}},{"min":{"speed":451.0,"boostInDuration":0.167,"boostSustainDuration":0.167,"boostOutDuration":0.467},"max":{"speed":500.0,"boostInDuration":0.3,"boostSustainDuration":1.467,"boostOutDuration":0.601}},{"min":{"speed":521.0,"boostInDuration":0.2,"boostSustainDuration":0.067,"boostOutDuration":0.901},"max":{"speed":568.0,"boostInDuration":0.4,"boostSustainDuration":1.5,"boostOutDuration":0.901}}]}},"Beginner":{"vmax":2254.1,"vboost":4050.7,"slide":0.78,"acc":1.335,"coast":3.203,"brake":1.468,"rev":880.0,"revAcc":1.001,"turn":{"max":87.0,"acc":4000.0,"curve":0.03544},"turnBrake":{"max":180.0,"acc":2000.0,"curve":0.00787},"turnRev":{"max":79.0,"acc":480.0,"curve":0.03544},"turnAir":{"max":87.0,"acc":800.0,"curve":0.01024},"turnHop":{"max":88.0,"acc":4000.0,"curve":0.03544},"combined":{"ratio":0.5},"jump":84400.0,"drift":{"minRatio":0.4,"stick":0.85,"fill":1.001,"avail":0.534,"offset":30.0,"offIn":0.901,"offOut":1.4,"maxTime":2.002,"traj":{"startToMid":2.002,"midToEnd":0.0,"mid":[0.62,0.66,0.45],"end":[0.62,0.66,0.45]},"boosts":[{"min":{"speed":421.0,"boostInDuration":0.1,"boostSustainDuration":0.2,"boostOutDuration":0.2},"max":{"speed":451.0,"boostInDuration":0.334,"boostSustainDuration":1.435,"boostOutDuration":0.634}},{"min":{"speed":451.0,"boostInDuration":0.167,"boostSustainDuration":0.167,"boostOutDuration":0.467},"max":{"speed":500.0,"boostInDuration":0.3,"boostSustainDuration":1.467,"boostOutDuration":0.601}},{"min":{"speed":521.0,"boostInDuration":0.2,"boostSustainDuration":0.067,"boostOutDuration":0.901},"max":{"speed":568.0,"boostInDuration":0.4,"boostSustainDuration":1.5,"boostOutDuration":0.901}}]}},"IntermediateA":{"vmax":2279.4,"vboost":4050.7,"slide":0.78,"acc":1.568,"coast":3.203,"brake":1.568,"rev":880.0,"revAcc":1.134,"turn":{"max":79.0,"acc":480.0,"curve":0.03544},"turnBrake":{"max":180.0,"acc":2000.0,"curve":0.00787},"turnRev":{"max":79.0,"acc":480.0,"curve":0.03544},"turnAir":{"max":82.0,"acc":800.0,"curve":0.01024},"turnHop":{"max":110.0,"acc":480.0,"curve":0.03544},"combined":{"ratio":0.5},"jump":84400.0,"drift":{"minRatio":0.45,"stick":0.85,"fill":1.001,"avail":0.534,"offset":30.0,"offIn":0.901,"offOut":1.4,"maxTime":2.001,"traj":{"startToMid":2.002,"midToEnd":0.0,"mid":[0.44,0.73,0.36],"end":[0.44,0.73,0.36]},"boosts":[{"min":{"speed":421.0,"boostInDuration":0.1,"boostSustainDuration":0.2,"boostOutDuration":0.2},"max":{"speed":451.0,"boostInDuration":0.334,"boostSustainDuration":1.435,"boostOutDuration":0.634}},{"min":{"speed":451.0,"boostInDuration":0.167,"boostSustainDuration":0.167,"boostOutDuration":0.467},"max":{"speed":500.0,"boostInDuration":0.3,"boostSustainDuration":1.467,"boostOutDuration":0.601}},{"min":{"speed":521.0,"boostInDuration":0.2,"boostSustainDuration":0.067,"boostOutDuration":0.901},"max":{"speed":568.0,"boostInDuration":0.4,"boostSustainDuration":1.5,"boostOutDuration":0.901}}]}},"IntermediateB":{"vmax":2362.9,"vboost":4050.7,"slide":0.78,"acc":1.502,"coast":3.301,"brake":1.568,"rev":880.0,"revAcc":1.134,"turn":{"max":82.0,"acc":3735.555908,"curve":0.03544},"turnBrake":{"max":180.0,"acc":2000.0,"curve":0.00787},"turnRev":{"max":79.0,"acc":480.0,"curve":0.03544},"turnAir":{"max":90.0,"acc":800.0,"curve":0.01024},"turnHop":{"max":110.0,"acc":480.0,"curve":0.03544},"combined":{"ratio":0.5},"jump":84400.0,"drift":{"minRatio":0.43,"stick":0.85,"fill":1.001,"avail":0.534,"offset":30.0,"offIn":0.901,"offOut":1.4,"maxTime":2.002,"traj":{"startToMid":2.002,"midToEnd":0.0,"mid":[0.5,0.8,0.5],"end":[0.5,0.8,0.5]},"boosts":[{"min":{"speed":421.0,"boostInDuration":0.1,"boostSustainDuration":0.2,"boostOutDuration":0.2},"max":{"speed":451.0,"boostInDuration":0.334,"boostSustainDuration":1.435,"boostOutDuration":0.634}},{"min":{"speed":451.0,"boostInDuration":0.167,"boostSustainDuration":0.167,"boostOutDuration":0.467},"max":{"speed":500.0,"boostInDuration":0.3,"boostSustainDuration":1.467,"boostOutDuration":0.601}},{"min":{"speed":521.0,"boostInDuration":0.2,"boostSustainDuration":0.067,"boostOutDuration":0.901},"max":{"speed":568.0,"boostInDuration":0.4,"boostSustainDuration":1.5,"boostOutDuration":0.901}}]}},"AdvancedB":{"vmax":2394.0,"vboost":4050.7,"slide":0.78,"acc":2.163,"coast":3.437,"brake":1.503,"rev":880.0,"revAcc":1.432,"turn":{"max":80.0,"acc":2500.0,"curve":0.03544},"turnBrake":{"max":180.0,"acc":2000.0,"curve":0.00787},"turnRev":{"max":79.0,"acc":480.0,"curve":0.03544},"turnAir":{"max":85.0,"acc":800.0,"curve":0.01024},"turnHop":{"max":90.0,"acc":510.0,"curve":0.03544},"combined":{"ratio":0.5},"jump":84400.0,"drift":{"minRatio":0.41,"stick":0.85,"fill":1.001,"avail":0.534,"offset":30.0,"offIn":0.901,"offOut":1.4,"maxTime":2.002,"traj":{"startToMid":0.535,"midToEnd":1.468,"mid":[0.15,0.7,0.25],"end":[0.12,0.7,0.1]},"boosts":[{"min":{"speed":401.0,"boostInDuration":0.1,"boostSustainDuration":0.25,"boostOutDuration":0.2},"max":{"speed":431.0,"boostInDuration":0.334,"boostSustainDuration":1.535,"boostOutDuration":0.635}},{"min":{"speed":470.0,"boostInDuration":0.167,"boostSustainDuration":0.172,"boostOutDuration":0.467},"max":{"speed":525.0,"boostInDuration":0.3,"boostSustainDuration":1.567,"boostOutDuration":0.601}},{"min":{"speed":546.0,"boostInDuration":0.2,"boostSustainDuration":0.072,"boostOutDuration":0.901},"max":{"speed":593.0,"boostInDuration":0.4,"boostSustainDuration":1.6,"boostOutDuration":0.901}}]}}};
export const STYLES = [['IntermediateA', 'Équilibré'], ['Advanced', 'Vitesse'], ['Beginner', 'Accélération'],
  ['IntermediateB', 'Virage'], ['AdvancedB', 'Dérapage']];

export const KART = {
  gravity: 4550,          // u/s2 : CSystemData._gravity -1000 (systemData.igz) x _gravityFactor 4,55 du kart (preset BaseKart)
  mass: 100,              // masse du kart (BaseKart) : _jumpImpulse 84400 / 100 -> 844 u/s vers le haut
  radius: 60, center: 63, // sphere du kart contre les murs (BaseKart)
  step: 35,               // marche franchie sans saut (u)
  followSlope: 33,        // cassure de pente suivie sans decoller (deg ; systemData _maxGroundSlopeToFollow)
  hopRise: 1.25, hopFall: 2.2,   // pesanteur pendant le saut : x1,25 a la montee, x2,2 apres le sommet (reglage a l oeil : saut vif comme en jeu)
  hopGap: 0.2,           // intervalle mini entre deux sauts (CDrivingArchetypeData._jumpMinimalSpamInterval)
  wallLoss: 0.35,         // vitesse perdue contre un mur de biais
  air: [[0.665, 450, 0.67, 0.4, 0.53], [1.0, 550, 0.435, 1.0, 0.565], [1.5, 650, 0.4, 1.0, 0.7]],   // temps en l'air -> turbo
  pad: { speed: 700, in: 0.3, sustain: 0.15, out: 0.3 },
  start: { speed: 500, in: 0.2, sustain: 1.0, out: 0.6 },   // depart turbo (regle)
  respawnDelay: 1.2,
  // camera : distance du jeu (CKartCameraSettings 178-320), champ horizontal du jeu (CKartCamera._fovStorage 1,59 rad = 91°)
  cam: { back: 300, up: 120, look: 60, ahead: 200, hfov: 91, hfovBoost: 100, vfovMax: 78 },
};

const DEG = Math.PI / 180;
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// commandes : clavier (touches physiques, AZERTY ou QWERTY) et manette « standard »
export function readInput(keys) {
  const k = c => keys.has(c);
  let steer = (k('ArrowRight') || k('KeyD') ? 1 : 0) - (k('ArrowLeft') || k('KeyA') ? 1 : 0);
  let gas = k('ArrowUp') || k('KeyW') ? 1 : 0, brake = k('ArrowDown') || k('KeyS') ? 1 : 0;
  let hop = k('Space') || k('KeyK'), boost = k('ShiftLeft') || k('ShiftRight') || k('KeyJ');
  const pads = navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : [];
  const pad = pads.find(p => p.mapping === 'standard') || pads[0];
  if (pad) {
    const b = i => pad.buttons[i] && (pad.buttons[i].pressed || pad.buttons[i].value > 0.4);
    const ax = pad.axes[0] || 0;
    if (Math.abs(ax) > 0.15) steer = Math.sign(ax) * (Math.abs(ax) - 0.15) / 0.85;
    if (b(14)) steer = -1; if (b(15)) steer = 1;
    if (b(0) || b(7)) gas = 1;                              // croix / A, ou R2
    if (b(2) || b(6)) brake = 1;                            // carre / X, ou L2
    if (b(5)) hop = true;                                   // R1 : saut / derapage
    if (b(4)) boost = true;                                 // L1 : turbo du derapage
  }
  return { steer: clamp(steer, -1, 1), gas, brake, hop, boost };
}

// turbo : montee, palier, descente (CKartBoostData) ; plusieurs a la fois : le plus fort compte
function boostValue(b) {
  const t = b.t;
  if (t < b.in) return b.speed * (b.in > 0 ? t / b.in : 1);
  if (t < b.in + b.sustain) return b.speed;
  const u = (t - b.in - b.sustain) / Math.max(1e-3, b.out);
  return u >= 1 ? 0 : b.speed * (1 - u);
}

// ctx : { ground(x, y, zHint) -> z | null, grid() -> {P, cells, CELL} | null, boosts() -> [...], fallZones() -> [...] }
export function createKart(ctx, start, styleName) {
  const A = ARCH[styleName] || ARCH.IntermediateA, K = KART;
  const s = {
    x: start.pos[0], y: start.pos[1], z: start.pos[2], yaw: start.yaw, v: 0, vz: 0, air: false, airT: 0, hopping: false,
    pitch: 0, roll: 0, gvz: 0, steerVis: 0, bodyYaw: 0, turnVel: 0,
    drift: null, gauge: 0, boosts: [], inPads: new Set(), hopHeld: false, boostHeld: false,
    wallT: 0, fell: false, events: [], boostAdd: 0, style: styleName,
  };
  const g0 = ctx.ground(s.x, s.y, s.z + 200);
  if (g0 != null) s.z = g0;

  function addBoost(b) { s.boosts.push({ speed: b.speed, in: b.in ?? b.boostInDuration, sustain: b.sustain ?? b.boostSustainDuration, out: b.out ?? b.boostOutDuration, t: 0 }); }

  // murs : triangles raides de la grille qui touchent la sphere du kart (au-dessus de la marche franchissable)
  const _n = [0, 0];
  function wallPush() {
    const G = ctx.grid(); if (!G) return null;
    const R = K.radius, cx = s.x, cy = s.y, cz = s.z + K.center, zMin = s.z + K.step;
    const C = G.CELL, Pt = G.P;
    let px = 0, py = 0, hit = false;
    const seen = new Set();
    for (let j = Math.floor((cy - R) / C); j <= Math.floor((cy + R) / C); j++) for (let i = Math.floor((cx - R) / C); i <= Math.floor((cx + R) / C); i++) {
      const l = G.cells.get(i * 100003 + j); if (!l) continue;
      for (let q = 0; q < l.length; q += 3) {
        const a = l[q], b = l[q + 1], c = l[q + 2], key = a * 7919 + b * 31 + c;
        if (seen.has(key)) continue; seen.add(key);
        const ax = Pt[a * 3], ay = Pt[a * 3 + 1], az = Pt[a * 3 + 2], bx = Pt[b * 3], by = Pt[b * 3 + 1], bz = Pt[b * 3 + 2];
        const qx = Pt[c * 3], qy = Pt[c * 3 + 1], qz = Pt[c * 3 + 2];
        const top = Math.max(az, bz, qz);
        if (top < zMin || Math.min(az, bz, qz) > cz + R) continue;
        const ux = bx - ax, uy = by - ay, uz = bz - az, wx = qx - ax, wy = qy - ay, wz = qz - az;
        let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
        const nl = Math.hypot(nx, ny, nz); if (nl < 1e-6) continue;
        nx /= nl; ny /= nl; nz /= nl;
        if (Math.abs(nz) > 0.6) continue;                    // pente de moins de ~53° : sol, pas mur
        const cp = closestOnTri(cx, cy, cz, ax, ay, az, bx, by, bz, qx, qy, qz);
        if (cp[2] < zMin) continue;
        const dx = cx - cp[0], dy = cy - cp[1], dz = cz - cp[2], d = Math.hypot(dx, dy, dz);
        if (d >= R) continue;
        const dh = Math.hypot(dx, dy);
        let hx, hy;
        if (dh > 1e-3) { hx = dx / dh; hy = dy / dh; } else { const h = Math.hypot(nx, ny) || 1; hx = nx / h; hy = ny / h; }
        px += hx * (R - d); py += hy * (R - d); hit = true;
      }
    }
    if (!hit) return null;
    const l = Math.hypot(px, py);
    _n[0] = px / (l || 1); _n[1] = py / (l || 1);
    return [px, py];
  }

  function respawn(at) {
    Object.assign(s, { x: at.pos[0], y: at.pos[1], z: at.pos[2], yaw: at.yaw, v: 0, vz: 0, air: false, airT: 0, drift: null,
      gauge: 0, boosts: [], gvz: 0, fell: false, hopping: false, turnVel: 0 });
    const g = ctx.ground(s.x, s.y, s.z + 300); if (g != null) s.z = g;
    s.inPads.clear();
  }

  // virage maxi (deg/s) selon la vitesse : nul a l'arret, plein des ~30 % de la vitesse maxi
  const turnAt = (T, v) => T.max * Math.min(1, Math.abs(v) / (A.vmax * 0.3)) * DEG;

  function step(dt, inp, canDrive) {
    const ev = s.events;
    const steer = canDrive ? inp.steer : 0, gas = canDrive ? inp.gas : 0, brake = canDrive ? inp.brake : 0;
    const hopPress = canDrive && inp.hop && !s.hopHeld, boostPress = canDrive && inp.boost && !s.boostHeld;
    s.hopHeld = inp.hop; s.boostHeld = inp.boost;

    // turbos en cours
    let add = 0;
    for (const b of s.boosts) { b.t += dt; add = Math.max(add, boostValue(b)); }
    s.boosts = s.boosts.filter(b => b.t < b.in + b.sustain + b.out);
    s.boostAdd = add;
    const vtop = Math.min(A.vboost, A.vmax * (gas && brake ? A.combined.ratio : 1) + add);

    // --- vitesse (courbes du jeu : duree pour aller de 0 a la vitesse maxi, de la vitesse maxi a 0) ---
    if (!s.air) {
      if (add > 0 && s.v >= 0 && s.v < vtop) s.v = Math.min(vtop, s.v + add * 4 * dt);       // le turbo pousse tout de suite
      if (gas && s.v >= -20) {
        if (s.v < vtop) s.v = Math.min(vtop, s.v + A.vmax / A.acc * Math.max(0.25, 1.35 * (1 - s.v / vtop)) * dt);
      } else if (brake) {
        if (s.v > 0) s.v = Math.max(0, s.v - A.vmax / A.brake * dt);
        else s.v = Math.max(-A.rev, s.v - A.rev / A.revAcc * dt);
      } else s.v -= Math.sign(s.v) * Math.min(Math.abs(s.v), A.vmax / A.coast * dt);
      if (s.v > vtop) s.v = Math.max(vtop, s.v - A.vmax / A.coast * 1.5 * dt);              // fin de turbo
      s.v -= K.gravity * 0.35 * Math.sin(s.pitch) * dt;                                       // les montees freinent
    }

    // --- saut (R1) et derapage : saut + volant a fond d'un cote, assez vite ---
    s.sinceHop = (s.sinceHop ?? 9) + dt;
    if (hopPress && !s.air && s.sinceHop >= K.hopGap) {                // _jumpMinimalSpamInterval du jeu : 0,2 s
      s.sinceHop = 0;
      // saut perpendiculaire a la route : garde la vitesse verticale de la pente (montee : le kart monte avec elle ;
      // descente : il ne s'envole pas loin du sol) ; avant : 844 u/s en absolu -> saut ecrase en montee, trop long en descente
      s.vz = s.gvz + A.jump / K.mass * Math.cos(s.pitch); s.air = true; s.airT = 0; s.hopping = true; ev.push('hop');
    }
    if (s.hopping && inp.hop && !s.drift && Math.abs(steer) >= Math.min(0.85, A.drift.stick) * 0.9 && s.v > A.vmax * A.drift.minRatio) {
      s.drift = { dir: Math.sign(steer), n: 0, t: 0, over: 0 }; s.gauge = 0; ev.push('drift');
    }
    if (s.drift && (!inp.hop || s.v < A.vmax * A.drift.minRatio * 0.6)) { s.drift = null; s.gauge = 0; ev.push('drift-end'); }
    if (s.drift && !s.hopping) {                             // la jauge avance aussi sur une petite bosse (pas pendant le saut)
      s.drift.t += dt;
      s.gauge = Math.min(1, s.gauge + dt / A.drift.fill);
      if (s.gauge >= 1 && (s.drift.over += dt) > 0.35) { s.gauge = 0; s.drift.over = 0; ev.push('backfire'); }   // trop tard : rate
      if (boostPress) {
        if (s.gauge >= A.drift.avail && s.drift.n < A.drift.boosts.length) {
          const B = A.drift.boosts[s.drift.n], f = clamp((s.gauge - A.drift.avail) / (1 - A.drift.avail), 0, 1);
          const L = (a, b) => a + (b - a) * f;
          addBoost({ speed: L(B.min.speed, B.max.speed), in: L(B.min.boostInDuration, B.max.boostInDuration),
                     sustain: L(B.min.boostSustainDuration, B.max.boostSustainDuration), out: L(B.min.boostOutDuration, B.max.boostOutDuration) });
          s.drift.n++; ev.push(f > 0.85 ? 'boost-perfect' : 'boost');
        } else ev.push('boost-miss');
        s.gauge = 0; s.drift.over = 0;
      }
    }

    // --- virage (deg/s du jeu) ---
    let rate;
    if (s.drift) {
      // trajectoire du derapage (CKartDriftTrajectory) : virage de base + volant vers l'interieur / l'exterieur
      const T = A.drift.traj, k = clamp(s.drift.t / Math.max(0.05, T.startToMid), 0, 1);
      const amp = [0, 1, 2].map(i => T.mid[i] * k + (T.mid[i] * 0.6) * (1 - k));
      const into = steer * s.drift.dir, base = turnAt(A.turnHop, s.v);
      const f = into >= 0 ? amp[0] + amp[1] * into : amp[0] + amp[2] * into;
      rate = -s.drift.dir * base * Math.max(0.03, f);
    } else if (s.air) rate = -steer * turnAt(s.hopping ? A.turnHop : A.turnAir, s.v) * 0.6;    // volant a droite (+1) : cap qui diminue
    else if (s.v < 0) rate = steer * turnAt(A.turnRev, s.v);
    else rate = -steer * turnAt(brake ? A.turnBrake : A.turn, s.v);
    if (s.wallT > 0) { s.wallT -= dt; rate *= 0.4; }
    s.turnVel += (rate - s.turnVel) * Math.min(1, dt * 14);                                   // le virage s'installe vite
    s.yaw = wrap(s.yaw + s.turnVel * dt);
    s.steerVis += (-steer * 0.45 - s.steerVis) * Math.min(1, dt * 10);
    const bodyT = s.drift ? -s.drift.dir * A.drift.offset * DEG : 0;                          // kart en travers (30°)
    s.bodyYaw += (bodyT - s.bodyYaw) * Math.min(1, dt / (s.drift ? A.drift.offIn : A.drift.offOut) * 3);

    // --- deplacement ---
    const fx = Math.cos(s.yaw), fy = Math.sin(s.yaw);
    const nx = s.x + fx * s.v * dt, ny = s.y + fy * s.v * dt;
    if (!s.air) {
      const g = ctx.ground(nx, ny, s.z + K.step);
      // le kart suit le sol tant que la pente ne casse pas de plus de 33° vers le bas (systemData _maxGroundSlopeToFollow) :
      // sommet de bosse franc, bord de tremplin, marche -> envol ; descente reguliere -> reste au sol
      // (avant : envol des que le sol descendait plus vite que la chute libre -> petits sauts dans les descentes)
      const run = Math.max(1, Math.abs(s.v) * dt), a0 = Math.atan2(s.gvz * dt, run);
      const a1 = g == null ? -Math.PI / 2 : Math.atan2(g - s.z, run);
      if (g == null || a0 - a1 > K.followSlope * DEG) {
        s.air = true; s.airT = 0; s.vz = s.gvz; s.hopping = false;
        s.x = nx; s.y = ny; s.z += s.gvz * dt;
      } else {
        s.gvz += ((g - s.z) / Math.max(dt, 1e-4) - s.gvz) * 0.35;
        s.x = nx; s.y = ny; s.z = g;
      }
    } else {
      // saut : retombee plus rapide que la montee (avant : parabole symetrique, le kart semblait suspendu en haut du saut)
      s.vz -= K.gravity * (s.hopping ? (s.vz < 0 ? K.hopFall : K.hopRise) : 1) * dt;
      s.airT += dt;
      const nz = s.z + s.vz * dt;
      const g = ctx.ground(nx, ny, Math.max(s.z, nz) + 20);
      s.x = nx; s.y = ny;
      // atterrissage (en montee le sol rattrape le kart qui monte encore : pas de condition de chute apres le decollage)
      if (g != null && nz <= g && (s.vz <= 50 || s.airT > 0.05)) {
        s.z = g; s.air = false; s.gvz = 0; s.vz = 0;
        if (!s.hopping) {                                     // turbo de temps en l'air (CKartAirTimeBoostData)
          const lvl = [...K.air].reverse().find(a => s.airT >= a[0]);
          if (lvl) { addBoost({ speed: lvl[1], in: lvl[2], sustain: lvl[3], out: lvl[4] }); ev.push('air-boost'); }
        }
        if (s.airT > 0.25) ev.push('land');
        s.hopping = false; s.airT = 0;
      } else s.z = nz;
    }

    // --- murs ---
    const push = wallPush();
    if (push) {
      s.x += push[0]; s.y += push[1];
      const sg = Math.sign(s.v || 1), into = -(fx * _n[0] + fy * _n[1]) * sg;   // 1 : mur de face
      if (into > 0.05) {
        if (into > 0.75 && Math.abs(s.v) > 600) { s.v = -s.v * 0.25; s.wallT = 0.35; ev.push('bump'); }
        else {
          const tx = fx + _n[0] * into * sg, ty = fy + _n[1] * into * sg;
          if (Math.hypot(tx, ty) > 1e-3) s.yaw = Math.atan2(ty, tx) + (s.v < 0 ? Math.PI : 0);
          s.v *= 1 - K.wallLoss * into;
          if (into > 0.3) ev.push('scrape');
        }
        s.boosts = s.boosts.filter(() => into < 0.5);         // _cancelOnWallHit
        if (s.drift && into > 0.5) { s.drift = null; s.gauge = 0; }
      }
    }
    if (brake && s.v > 0) s.boosts = [];                      // _cancelOnBrake

    // --- assiette (pente et devers sous les roues) ---
    if (!s.air) {
      const cx = Math.cos(s.yaw), cy = Math.sin(s.yaw), L = 70, W = 50;
      const at = (dx, dy) => { const z = ctx.ground(s.x + dx, s.y + dy, s.z + K.step); return z == null || Math.abs(z - s.z) > 60 ? s.z : z; };
      const gf = at(cx * L, cy * L), gb = at(-cx * L, -cy * L), gl = at(-cy * W, cx * W), gr = at(cy * W, -cx * W);
      const pT = Math.atan2(gf - gb, 2 * L), rT = Math.atan2(gl - gr, 2 * W), k = Math.min(1, dt * 12);
      s.pitch += (pT - s.pitch) * k; s.roll += (rT - s.roll) * k;
    } else if (!s.hopping) { s.pitch *= 1 - Math.min(1, dt * 1.5); s.roll *= 1 - Math.min(1, dt * 3); }   // saut : garde l'assiette de la pente

    // --- boosters de la piste (zone de l'editeur, puissance et duree du booster) ---
    const now = new Set();
    for (const b of ctx.boosts()) {
      const dx = s.x - b.pos[0], dy = s.y - b.pos[1], c = Math.cos(-(b.yaw || 0)), sn = Math.sin(-(b.yaw || 0));
      const lx = dx * c - dy * sn, ly = dx * sn + dy * c, lz = s.z + K.center - b.pos[2];
      if (Math.abs(lx) <= b.dims[0] / 2 && Math.abs(ly) <= b.dims[1] / 2 && Math.abs(lz) <= b.dims[2] / 2 + 60) {
        now.add(b);
        if (!s.inPads.has(b)) {
          const sp = b.speed ?? K.pad.speed, du = b.duration ?? 0.5;
          addBoost({ speed: sp, in: K.pad.in, sustain: Math.max(K.pad.sustain, du - K.pad.in), out: K.pad.out });
          s.v = Math.max(s.v, Math.min(A.vboost, A.vmax + sp * 0.5));       // _minimumTotalSpeed : elan immediat
          ev.push('pad');
        }
      }
    }
    s.inPads = now;

    // --- chute : zone de chute, ou trop longtemps dans le vide ---
    for (const z of ctx.fallZones()) {
      const dx = s.x - z.pos[0], dy = s.y - z.pos[1], c = Math.cos(-(z.yaw || 0)), sn = Math.sin(-(z.yaw || 0));
      const lx = dx * c - dy * sn, ly = dx * sn + dy * c, lz = s.z - z.pos[2];
      if (Math.abs(lx) <= z.dims[0] / 2 && Math.abs(ly) <= z.dims[1] / 2 && Math.abs(lz) <= z.dims[2] / 2) { s.fell = true; break; }
    }
    if (s.air && (s.airT > 5 || s.vz < -6000)) s.fell = true;
  }

  return { s, step, respawn, addBoost, arch: A };
}

function closestOnTri(px, py, pz, ax, ay, az, bx, by, bz, cx, cy, cz) {
  // Ericson, Real-Time Collision Detection 5.1.5
  const abx = bx - ax, aby = by - ay, abz = bz - az, acx = cx - ax, acy = cy - ay, acz = cz - az;
  const apx = px - ax, apy = py - ay, apz = pz - az;
  const d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz;
  if (d1 <= 0 && d2 <= 0) return [ax, ay, az];
  const bpx = px - bx, bpy = py - by, bpz = pz - bz;
  const d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz;
  if (d3 >= 0 && d4 <= d3) return [bx, by, bz];
  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); return [ax + abx * v, ay + aby * v, az + abz * v]; }
  const cpx = px - cx, cpy = py - cy, cpz = pz - cz;
  const d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz;
  if (d6 >= 0 && d5 <= d6) return [cx, cy, cz];
  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); return [ax + acx * w, ay + acy * w, az + acz * w]; }
  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) {
    const w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); return [bx + (cx - bx) * w, by + (cy - by) * w, bz + (cz - bz) * w];
  }
  const den = 1 / (va + vb + vc), v = vb * den, w = vc * den;
  return [ax + abx * v + acx * w, ay + aby * v + acy * w, az + abz * v + acz * w];
}
