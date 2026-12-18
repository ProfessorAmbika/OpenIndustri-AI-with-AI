// World 2 — Building construction site ("Block B", fictional).
// Layout (metres, x east, z north) mirrors the petrochem world so every
// mission step lands in a familiar place: site gate at the south, briefing
// point by the site-office cabins, the scaffold work area in the centre with
// the documents canopy at its entrance, the crane exclusion zone to the east
// and the concrete frame of Block B along the north edge.
import { CreateGround, TransformNode, Vector3, type Mesh } from "../babylon";
import { briefingPoint, docsShelter, hatch, safetyBoard, supervisorNpc, type Animated } from "./common";
import { Kit, PALETTE, langFont } from "./kit";
import { groundTexture, infoBoard, paint, tagAnchor, zoneBorder } from "./petrochem";
import type { Anchor, WorldBuild, WorldContext } from "./types";

const V = (x: number, y: number, z: number) => new Vector3(x, y, z);
const WOOD = "#b7894e";
const HOARDING = "#2f6a48";
const CONCRETE = "#b9b5aa";

export function buildConstruction(ctx: WorldContext): WorldBuild {
  const { scene, t } = ctx;
  const kit = new Kit(scene);
  const anchors = new Map<string, Anchor>();
  const animated: Animated[] = [];
  const variant = ctx.mission.activeVariant ?? "A";

  // ---------------------------------------------------------------- ground & markings
  const ground = CreateGround("ground", { width: 140, height: 140 }, scene);
  ground.material = groundTexture(kit, "#7d6d55", "rgba(255,255,255,0.04)", 140);
  ground.receiveShadows = true;
  ground.isPickable = true;
  paint(kit, 0, 4.5, 11, 10, "#9c958a", 1, 0.008); // compacted hardstanding in the work area
  paint(kit, 0, -11.5, 2.4, 23, "#5f5a52", 1, 0.01); // gravel pedestrian route
  paint(kit, -1.25, -11.5, 0.12, 23, PALETTE.orange);
  paint(kit, 1.25, -11.5, 0.12, 23, PALETTE.orange);
  paint(kit, -2.5, -12, 3.2, 2.0, "#5f5a52", 1, 0.011);
  briefingPoint(kit, ctx, -3, -12.6);
  zoneBorder(kit, -5, 5, 0, 9, PALETTE.yellow);
  paint(kit, 11.5, 5.5, 7, 7, "#5b2a2a", 0.55, 0.009);
  zoneBorder(kit, 8, 15, 2, 9, PALETTE.red);
  kit.map.push({ kind: "rect", rect: { minX: -5, maxX: 5, minZ: 0, maxZ: 9 }, fill: "rgba(255,194,61,0.12)", stroke: PALETTE.yellow });
  hatch(kit, 8, 15, 2, 9, "rgba(232,66,63,0.18)");
  kit.map.push({ kind: "line", pts: [[0, -23], [0, 0]], stroke: "#8a7f6d", width: 6 });

  // ---------------------------------------------------------------- hoarding & site gate
  const hoarding = (a: [number, number], b: [number, number]) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const rot = Math.atan2(b[0] - a[0], b[1] - a[1]);
    kit.box(0.08, 2.4, len, V((a[0] + b[0]) / 2, 1.2, (a[1] + b[1]) / 2), HOARDING, { rotY: rot, pickable: false, outline: true });
    kit.map.push({ kind: "line", pts: [a, b], stroke: "#4f8a63", width: 3 });
  };
  hoarding([-20, -17], [-4, -17]);
  hoarding([4, -17], [20, -17]);
  hoarding([-20, -17], [-20, 13]);
  hoarding([20, -17], [20, 13]);
  kit.box(0.4, 4.6, 0.4, V(-4, 2.3, -17), PALETTE.orange, { collider: true, outline: true });
  kit.box(0.4, 4.6, 0.4, V(4, 2.3, -17), PALETTE.orange, { collider: true, outline: true });
  kit.box(8.6, 0.9, 0.4, V(0, 4.8, -17), PALETTE.navy, { outline: true });
  kit.plate(() => t("world.label.cnGate"), 8.2, 0.75, V(0, 4.8, -17.22), Math.PI, { bg: PALETTE.navy, fg: "#fff" });
  // Mesh gate leaves swung open.
  kit.box(0.06, 2.0, 3.4, V(-5.6, 1.0, -18.6), kit.mat("#9aa3ad", { alpha: 0.6 }), { pickable: false });
  kit.box(0.06, 2.0, 3.4, V(5.6, 1.0, -18.6), kit.mat("#9aa3ad", { alpha: 0.6 }), { pickable: false });
  kit.sign("mandatory", () => t("world.sign.cnPpe"), V(-5.2, 1.6, -17.06), Math.PI);
  kit.sign("warning", () => t("world.sign.cnHeights"), V(5.2, 1.6, -17.06), Math.PI);

  // ---------------------------------------------------------------- site office cabins + supervisor (Scenes 01–03)
  kit.building({ minX: -13, maxX: -6.5, minZ: -15, maxZ: -9 }, 2.9, "#2f6db5", { door: { side: "e" }, sign: () => t("world.label.cnSiteOffice"), signColors: { bg: PALETTE.white, fg: "#111" }, windows: true, roof: "#c7ccd3" });
  kit.box(6.6, 2.6, 2.5, V(-9.75, 4.25, -13.6), "#d9852b", { outline: true }); // stacked welfare cabin
  infoBoard(kit, () => t("world.label.noticeBoard"), () => [t("world.notice.cn1"), t("world.notice.cn2"), t("world.notice.cn3")], 2.2, 1.5, V(-6.44, 1.6, -10.4), Math.PI / 2, PALETTE.orange);
  supervisorNpc(kit, ctx, anchors, animated, { suit: "#3a4a5c", helmet: "#f2f2ee", vest: "#9bd630" });
  // Stores container (east of the route).
  kit.building({ minX: 8, maxX: 15, minZ: -15, maxZ: -10.5 }, 2.7, "#d6a42b", { door: { side: "w" }, sign: () => t("world.label.cnStores"), signColors: { bg: PALETTE.navy, fg: "#fff" } });
  // Cement bags, rebar stack and a mixer between the route and the stores.
  for (let i = 0; i < 3; i++) kit.box(1.1, 0.25, 0.8, V(9.6, 0.13 + i * 0.26, -7.6), "#d8d2c4", { outline: true });
  kit.box(1.3, 0.14, 1.0, V(9.6, 0.07, -7.6), WOOD, { collider: true });
  for (let i = 0; i < 9; i++) kit.cyl(0.05, 6, V(12.2 + (i % 3) * 0.12, 0.12 + Math.floor(i / 3) * 0.1, -7.2), "#7b4a2e", { rotX: Math.PI / 2 });
  kit.addCollider(12.3, -7.2, 0.6, 6);
  kit.box(1.8, 0.3, 1.2, V(15.5, 0.55, -4), PALETTE.steelDark, { collider: true });
  const drum = kit.cyl(1.2, 1.5, V(15.5, 1.35, -4), PALETTE.orange, { rotZ: Math.PI / 2.6, outline: true, top: 0.7 });
  animated.push({ update: (dt) => (drum.rotation.y += dt * 1.2) });

  // ---------------------------------------------------------------- work-area barricade, entrance signs
  kit.barrier([-5, 0], [-1.5, 0]);
  kit.barrier([1.5, 0], [5, 0]);
  kit.barrier([-5, 0], [-5, 9]);
  kit.barrier([5, 0], [5, 9]);
  kit.sign("warning", () => t("world.sign.cnFalling"), V(-2.2, 1.6, -0.06), Math.PI, 0.75);
  kit.sign("mandatory", () => t("world.sign.cnPpe"), V(2.2, 1.6, -0.06), Math.PI, 0.75);
  kit.plate(() => t("world.zone.scaffoldBay"), 2.8, 0.4, V(0, 2.6, -0.05), Math.PI, { bg: PALETTE.yellow, fg: "#111" });
  kit.box(0.12, 2.8, 0.12, V(-1.5, 1.4, 0), PALETTE.yellow);
  kit.box(0.12, 2.8, 0.12, V(1.5, 1.4, 0), PALETTE.yellow);

  // ---------------------------------------------------------------- Block B concrete frame (north)
  const frameMin = -14;
  const frameMax = 10;
  for (let x = frameMin; x <= frameMax; x += 4) {
    for (const z of [9.6, 13.3, 17]) kit.box(0.45, 10.5, 0.45, V(x, 5.25, z), CONCRETE, { outline: z === 9.6 });
    for (let k = 0; k < 4; k++) kit.cyl(0.03, 0.9, V(x - 0.12 + (k % 2) * 0.24, 10.95, 9.6 - 0.12 + Math.floor(k / 2) * 0.24), "#7b4a2e"); // starter bars
  }
  for (const y of [3.5, 7.0, 10.5]) {
    kit.box(frameMax - frameMin + 0.8, 0.3, 8.2, V((frameMin + frameMax) / 2, y, 13.3), CONCRETE, { shadow: true, outline: true });
    // Edge protection on every slab edge except the bay served by SC-07.
    for (const [a, b] of [[frameMin - 0.3, -4.6], [2.6, frameMax + 0.3]] as const) {
      kit.box(b - a, 0.06, 0.06, V((a + b) / 2, y + 1.0, 9.3), PALETTE.yellow, { pickable: false });
      kit.box(b - a, 0.06, 0.06, V((a + b) / 2, y + 0.5, 9.3), PALETTE.yellow, { pickable: false });
    }
  }
  kit.box(0.5, 10.5, 8.2, V(frameMax + 0.5, 5.25, 13.3), "#a9a59b"); // shear wall
  kit.plate(() => t("world.label.cnBlock"), 2.4, 0.6, V(-8, 3.1, 9.28), Math.PI, { bg: PALETTE.navy, fg: "#fff" });
  kit.colliders.push({ minX: frameMin - 0.5, maxX: frameMax + 0.8, minZ: 9.25, maxZ: 17.5 });
  kit.map.push({ kind: "rect", rect: { minX: frameMin, maxX: frameMax, minZ: 9.4, maxZ: 17.2 }, fill: "#6f6b63", stroke: "#bdb7aa", label: "B" });
  // Cable-tray brackets waiting on the Level 2 slab edge (the task).
  for (let x = -3.6; x <= 1.8; x += 1.8) kit.box(0.3, 0.3, 0.06, V(x, 7.6, 9.28), PALETTE.steel, { pickable: false });

  // ---------------------------------------------------------------- scaffold SC-07 (Scenes 05–08)
  const xs = [-4.4, -2.7, -1.0, 0.7, 2.4];
  const zOut = 6.8;
  const zIn = 8.8;
  const lifts = [2.0, 4.0, 6.0];
  const tube = PALETTE.steel;
  const scaffoldMeshes: Mesh[] = [];
  for (const x of xs) for (const z of [zOut, zIn]) scaffoldMeshes.push(kit.cyl(0.06, 7.2, V(x, 3.6, z), tube, { shadow: true }));
  for (const y of [0.15, ...lifts]) {
    for (const z of [zOut, zIn]) scaffoldMeshes.push(kit.pipe(V(xs[0], y, z), V(xs[xs.length - 1], y, z), 0.05, tube));
    for (const x of xs) scaffoldMeshes.push(kit.pipe(V(x, y, zOut), V(x, y, zIn), 0.05, tube));
  }
  // Sole boards / base plates.
  for (const x of xs) for (const z of [zOut, zIn]) kit.box(0.3, 0.05, 0.3, V(x, 0.03, z), WOOD, { pickable: false });
  // Facade bracing on the outer face.
  scaffoldMeshes.push(kit.pipe(V(xs[0], 0.2, zOut - 0.05), V(xs[2], 6.0, zOut - 0.05), 0.045, tube));
  scaffoldMeshes.push(kit.pipe(V(xs[2], 0.2, zOut - 0.05), V(xs[4], 6.0, zOut - 0.05), 0.045, tube));
  // Boards on every lift, rails and toe boards on the outer face — except the opened east bay of lift 2.
  const gapBay = { x0: xs[3], x1: xs[4], y: lifts[1] };
  for (const y of lifts) {
    scaffoldMeshes.push(kit.box(xs[4] - xs[0] + 0.3, 0.06, zIn - zOut, V((xs[0] + xs[4]) / 2, y + 0.06, (zOut + zIn) / 2), WOOD, { outline: true }));
    for (let i = 0; i < xs.length - 1; i++) {
      if (y === gapBay.y && i === 3) continue;
      const cx = (xs[i] + xs[i + 1]) / 2;
      const len = xs[i + 1] - xs[i];
      scaffoldMeshes.push(kit.box(len, 0.05, 0.05, V(cx, y + 1.0, zOut), PALETTE.yellow));
      scaffoldMeshes.push(kit.box(len, 0.05, 0.05, V(cx, y + 0.5, zOut), tube));
      scaffoldMeshes.push(kit.box(len, 0.15, 0.03, V(cx, y + 0.17, zOut - 0.02), PALETTE.yellow));
    }
  }
  // Materials landed at lift 2 by the night crew.
  kit.box(1.2, 0.2, 0.8, V(-1.8, gapBay.y + 0.2, 7.8), WOOD, { pickable: false });
  for (let i = 0; i < 4; i++) kit.cyl(0.05, 1.6, V(-0.2, gapBay.y + 0.15 + i * 0.06, 7.6 + i * 0.05), tube, { rotZ: Math.PI / 2, pickable: false });
  kit.addCollider((xs[0] + xs[4]) / 2, (zOut + zIn) / 2, xs[4] - xs[0] + 0.2, zIn - zOut + 0.2);
  const idPlate = kit.plate(() => "SC-07", 0.7, 0.24, V(-1.85, 1.3, zOut - 0.06), Math.PI, { bg: PALETTE.yellow, fg: "#111" });
  scaffoldMeshes.push(idPlate);
  tagAnchor(anchors, "scaffold_sc07", "interactable", V(-1.0, 1.6, zOut), scaffoldMeshes);
  kit.map.push({ kind: "rect", rect: { minX: xs[0], maxX: xs[4], minZ: zOut, maxZ: zIn }, fill: "#c9a46a", stroke: "#fff", label: "SC-07" });

  // Open guardrail section (lift 2, east bay): a sagging tape where the rail should be.
  const tapeMat = kit.mat(PALETTE.red, { emissive: 0.5 });
  const gapMeshes: Mesh[] = [
    kit.box(gapBay.x1 - gapBay.x0, 0.05, 0.02, V((gapBay.x0 + gapBay.x1) / 2, gapBay.y + 0.75, zOut - 0.02), tapeMat, { rotZ: 0.06 }),
    kit.box(0.5, 0.06, 0.4, V(gapBay.x1 - 0.3, gapBay.y + 0.1, zOut + 0.25), PALETTE.yellow), // toe board lying on the deck
    kit.box(gapBay.x1 - gapBay.x0, 0.9, 0.02, V((gapBay.x0 + gapBay.x1) / 2, gapBay.y + 0.55, zOut - 0.04), kit.mat("#ffffff", { alpha: 0.02 })), // invisible pick surface
  ];
  tagAnchor(anchors, "guardrail_gap", "interactable", V((gapBay.x0 + gapBay.x1) / 2, gapBay.y + 0.6, zOut), gapMeshes);
  kit.map.push({ kind: "line", pts: [[gapBay.x0, zOut - 0.2], [gapBay.x1, zOut - 0.2]], stroke: PALETTE.red, width: 3 });

  // Ladder bay (west end) with a self-closing access gate and the tag holder.
  const ladderX = -3.9;
  const ladder: Mesh[] = [];
  for (const dx of [-0.22, 0.22]) ladder.push(kit.box(0.06, 2.3, 0.06, V(ladderX + dx, 1.1, 6.55), PALETTE.steelDark, { rotX: -0.18 }));
  for (let y = 0.3; y < 2.1; y += 0.3) ladder.push(kit.box(0.44, 0.04, 0.04, V(ladderX, y, 6.68 - y * 0.18), PALETTE.steelDark));
  const gate: Mesh[] = [
    kit.box(0.06, 1.1, 0.06, V(ladderX - 0.35, 0.55, 6.15), PALETTE.yellow, { outline: true }),
    kit.box(0.06, 1.1, 0.06, V(ladderX + 0.35, 0.55, 6.15), PALETTE.yellow, { outline: true }),
    kit.box(0.7, 0.06, 0.06, V(ladderX, 1.05, 6.15), PALETTE.yellow),
    kit.box(0.7, 0.06, 0.06, V(ladderX, 0.6, 6.15), PALETTE.yellow),
    kit.box(0.08, 0.08, 0.04, V(ladderX + 0.3, 1.25, 6.12), "#333"), // empty sign hook
    ...ladder,
  ];
  kit.addCollider(ladderX, 6.4, 0.9, 0.6);
  tagAnchor(anchors, "ladder_gate", "interactable", V(ladderX, 0.9, 6.15), gate);

  const tagPos = V(-2.85, 0, 6.15);
  const tagMeshes: Mesh[] = [
    kit.box(0.08, 1.5, 0.08, V(tagPos.x, 0.75, tagPos.z), PALETTE.steelDark),
    kit.label(0.5, 0.62, V(tagPos.x, 1.5, tagPos.z - 0.05), Math.PI, (c, w, h) => {
      c.fillStyle = "#1c2a3f";
      c.fillRect(0, 0, w, h);
      c.fillStyle = "#fff";
      c.textAlign = "center";
      c.font = langFont(900, h * 0.1);
      c.fillText(t("world.label.cnTagBoard"), w / 2, h * 0.13, w * 0.9);
      c.fillText("SC-07", w / 2, h * 0.25, w * 0.9);
      // The insert reflects the scenario variant being played.
      const slot = { x: w * 0.12, y: h * 0.33, w: w * 0.76, h: h * 0.6 };
      c.strokeStyle = "#cfd6e0";
      c.lineWidth = w * 0.02;
      c.setLineDash([w * 0.04, w * 0.03]);
      c.strokeRect(slot.x, slot.y, slot.w, slot.h);
      c.setLineDash([]);
      if (variant === "B" || variant === "C") {
        c.fillStyle = "#2fbf71";
        c.fillRect(slot.x, slot.y, slot.w, slot.h);
        c.fillStyle = "#fff";
        c.font = langFont(900, h * 0.09);
        c.fillText(variant === "B" ? t("world.label.cnTagSafe") : "SC-06", w / 2, slot.y + slot.h * 0.4, slot.w * 0.9);
        c.font = langFont(700, h * 0.065);
        c.fillText(variant === "B" ? t("world.label.cnTagOld") : t("world.label.cnTagSafe"), w / 2, slot.y + slot.h * 0.7, slot.w * 0.9);
      } else {
        c.fillStyle = "#ff8a8a";
        c.font = langFont(900, h * 0.085);
        c.fillText(t("world.label.cnNoTag"), w / 2, slot.y + slot.h * 0.55, slot.w * 0.9);
      }
    }),
  ];
  kit.addCollider(tagPos.x, tagPos.z, 0.25, 0.25);
  tagAnchor(anchors, "scaffold_tag", "interactable", V(tagPos.x, 1.5, tagPos.z), tagMeshes);

  // ---------------------------------------------------------------- falling-object barricade (one barrier pushed aside)
  kit.barrier([-0.8, 5.9], [2.6, 5.9]);
  const moved: Mesh[] = kit.barrier([-2.5, 5.0], [-1.4, 4.5]);
  moved.push(kit.sign("danger", () => t("world.sign.cnFalling"), V(0.9, 1.55, 5.84), Math.PI, 0.5));
  tagAnchor(anchors, "barricade", "interactable", V(-1.9, 0.7, 4.75), moved);

  // ---------------------------------------------------------------- mobile tower SC-06 (distractor)
  const tw = V(-3.55, 0, 3.0);
  const tower: Mesh[] = [];
  for (const [dx, dz] of [[-0.6, -0.6], [0.6, -0.6], [-0.6, 0.6], [0.6, 0.6]] as const) {
    tower.push(kit.cyl(0.05, 4.2, V(tw.x + dx, 2.25, tw.z + dz), "#3c7fd1"));
    tower.push(kit.cyl(0.18, 0.12, V(tw.x + dx, 0.09, tw.z + dz), "#222", { rotZ: Math.PI / 2 }));
  }
  for (const y of [0.5, 1.5, 2.5, 3.5]) {
    tower.push(kit.box(1.25, 0.04, 0.04, V(tw.x, y, tw.z - 0.6), "#3c7fd1"));
    tower.push(kit.box(1.25, 0.04, 0.04, V(tw.x, y, tw.z + 0.6), "#3c7fd1"));
  }
  tower.push(kit.box(1.3, 0.06, 1.3, V(tw.x, 3.5, tw.z), WOOD, { outline: true }));
  tower.push(kit.plate(() => "SC-06", 0.6, 0.22, V(tw.x, 1.2, tw.z - 0.64), Math.PI, { bg: PALETTE.yellow, fg: "#111" }));
  kit.addCollider(tw.x, tw.z, 1.4, 1.4);
  tagAnchor(anchors, "scaffold_sc06", "interactable", V(tw.x, 1.4, tw.z), tower);
  kit.map.push({ kind: "rect", rect: { minX: tw.x - 0.7, maxX: tw.x + 0.7, minZ: tw.z - 0.7, maxZ: tw.z + 0.7 }, fill: "#3c7fd1", stroke: "#fff", label: "SC-06" });

  // ---------------------------------------------------------------- harness rack (optional check)
  const hr = V(3.6, 0, 2.2);
  const rack: Mesh[] = [
    kit.box(0.08, 1.8, 0.08, V(hr.x - 0.5, 0.9, hr.z), PALETTE.steelDark),
    kit.box(0.08, 1.8, 0.08, V(hr.x + 0.5, 0.9, hr.z), PALETTE.steelDark),
    kit.box(1.1, 0.06, 0.06, V(hr.x, 1.7, hr.z), PALETTE.steelDark),
  ];
  for (const dx of [-0.25, 0.2]) {
    rack.push(kit.box(0.34, 0.75, 0.08, V(hr.x + dx, 1.25, hr.z - 0.05), PALETTE.orange, { outline: true }));
    rack.push(kit.cyl(0.03, 0.9, V(hr.x + dx + 0.12, 1.1, hr.z - 0.1), "#1b1b1b"));
  }
  kit.addCollider(hr.x, hr.z, 1.1, 0.3);
  tagAnchor(anchors, "harness_rack", "interactable", V(hr.x, 1.2, hr.z), rack);

  // ---------------------------------------------------------------- documents canopy, checklist board, safety board
  docsShelter(kit, ctx, anchors, { title: () => t("world.label.cnDocsDesk"), roof: PALETTE.orange, deskTop: WOOD });
  safetyBoard(kit, ctx, anchors, PALETTE.green);
  kit.cyl(0.18, 0.55, V(6.8, 0.3, -2.0), PALETTE.red, { outline: true });

  // ---------------------------------------------------------------- tower crane + exclusion zone (east)
  for (const [x, z] of [[8, 2], [15, 2], [8, 9], [15, 9], [8, 5.5], [15, 5.5], [11.5, 2], [11.5, 9]] as const) kit.box(0.08, 1.0, 0.08, V(x, 0.5, z), "#e8e8e8");
  const excl = kit.mat(PALETTE.red, { emissive: 0.4 });
  kit.box(7, 0.06, 0.02, V(11.5, 0.95, 2), excl, { pickable: false });
  kit.box(7, 0.06, 0.02, V(11.5, 0.95, 9), excl, { pickable: false });
  kit.box(0.02, 0.06, 7, V(8, 0.95, 5.5), excl, { pickable: false });
  kit.box(0.02, 0.06, 7, V(15, 0.95, 5.5), excl, { pickable: false });
  kit.sign("danger", () => t("world.sign.cnSuspended"), V(7.94, 1.3, 4.0), -Math.PI / 2, 0.7);
  const mastX = 17.6;
  const mastZ = 5.5;
  kit.box(1.6, 0.6, 1.6, V(mastX, 0.3, mastZ), CONCRETE, { collider: true });
  for (let y = 0.6; y < 20; y += 1.6) {
    for (const [dx, dz] of [[-0.6, -0.6], [0.6, -0.6], [-0.6, 0.6], [0.6, 0.6]] as const) kit.box(0.12, 1.6, 0.12, V(mastX + dx, y + 0.8, mastZ + dz), PALETTE.yellow, { pickable: false });
    kit.box(1.3, 0.08, 0.08, V(mastX, y + 1.55, mastZ - 0.6), PALETTE.yellow, { pickable: false });
  }
  const slew = new TransformNode("craneSlew", scene);
  slew.position.set(mastX, 20.4, mastZ);
  const jibLen = 16;
  const jib = kit.box(jibLen, 0.9, 0.9, V(-jibLen / 2 + 0.5, 0, 0), PALETTE.yellow, { parent: slew, outline: true, pickable: false });
  const counter = kit.box(5, 0.7, 0.9, V(2.8, 0, 0), PALETTE.yellow, { parent: slew, pickable: false });
  kit.box(1.6, 1.2, 1.2, V(4.6, -0.6, 0), CONCRETE, { parent: slew, pickable: false });
  kit.box(1.4, 1.4, 1.3, V(0.6, -1.0, 0), "#e8e8e8", { parent: slew, outline: true, pickable: false });
  const trolleyX = -6.1;
  const ropeLen = 15;
  const rope = kit.box(0.04, ropeLen, 0.04, V(trolleyX, -ropeLen / 2 - 0.4, 0), "#222", { parent: slew, pickable: false });
  const load = kit.box(2.4, 0.5, 1.0, V(trolleyX, -ropeLen - 0.6, 0), "#7b4a2e", { parent: slew, outline: true, pickable: false });
  kit.box(2.6, 0.12, 1.1, V(trolleyX, -ropeLen - 0.3, 0), PALETTE.orange, { parent: slew, pickable: false });
  void jib;
  void counter;
  animated.push({
    update: (_dt, time) => {
      slew.rotation.y = 0.16 * Math.sin(time * 0.12);
      load.position.z = 0.08 * Math.sin(time * 0.9);
      rope.rotation.x = 0.004 * Math.sin(time * 0.9);
    },
  });
  kit.circles.push({ x: mastX, z: mastZ, r: 1.1 });
  kit.map.push({ kind: "circle", x: mastX, z: mastZ, r: 0.8, fill: PALETTE.yellow });
  kit.map.push({ kind: "line", pts: [[mastX + 4, mastZ], [mastX - jibLen + 0.5, mastZ]], stroke: "#e0b93d", width: 2, dash: [3, 2] });

  // ---------------------------------------------------------------- site clutter & lighting
  for (const [x, z] of [[-6, -6], [6, -6], [-8, 8.5], [8, -16], [-16, 2]] as const) kit.lightPole(x, z);
  kit.sphere(3.2, V(-14, -0.6, 4), "#a58d63", { pickable: false }).scaling.y = 0.45; // sand heap
  kit.box(1.2, 0.14, 1.0, V(-8, 0.07, 2), WOOD, { collider: true });
  kit.box(1.0, 0.8, 0.8, V(-8, 0.55, 2), "#c49a5c", { outline: true });
  const barrow = [kit.box(0.7, 0.35, 0.5, V(-9.4, 0.5, 4.2), "#2f6db5", { outline: true, rotY: 0.4 }), kit.cyl(0.32, 0.1, V(-9.0, 0.16, 4.5), "#222", { rotZ: Math.PI / 2, rotY: 0.4 })];
  void barrow;
  kit.addCollider(-9.3, 4.3, 0.9, 0.9);
  // Skip (waste container) by the hoarding.
  kit.box(3.2, 1.4, 1.8, V(-15.5, 0.7, -4), "#d9852b", { collider: true, outline: true });

  return {
    id: "construction",
    bounds: { minX: -19.5, maxX: 19.5, minZ: -23.5, maxZ: 9.0 },
    colliders: kit.colliders,
    circles: kit.circles,
    map: kit.map,
    anchors,
    update: (dt, time, player) => animated.forEach((a) => a.update(dt, time, player)),
    relabel: () => kit.relabel(),
    shadowCasters: kit.shadowCasters,
  };
}
