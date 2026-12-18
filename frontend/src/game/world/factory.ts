// World 3 — Heavy machining hall ("Bay 2", fictional).
// Same macro layout as the other worlds: entrance (roller-door opening) at the
// south, shift office with the briefing point to the west, the fenced MC-14
// machine cell in the centre with the documents pod at its entrance, the
// forklift aisle (restricted for pedestrians) to the east and storage racking,
// a conveyor line and an overhead crane around the hall.
import { Color3, CreateGround, StandardMaterial, TransformNode, Vector3, type Mesh } from "../babylon";
import { briefingPoint, docsShelter, hatch, safetyBoard, supervisorNpc, type Animated } from "./common";
import { Kit, PALETTE, langFont } from "./kit";
import { groundTexture, infoBoard, paint, tagAnchor, zoneBorder } from "./petrochem";
import type { Anchor, WorldBuild, WorldContext } from "./types";

const V = (x: number, y: number, z: number) => new Vector3(x, y, z);
const MACHINE = "#e4e8ec";
const MACHINE_TRIM = "#2f5f9e";
const WALL = "#c4cbd3";
const HALL = { minX: -20, maxX: 20, minZ: -17, maxZ: 13, h: 9 };

export function buildFactory(ctx: WorldContext): WorldBuild {
  const { scene, t } = ctx;
  const kit = new Kit(scene);
  const anchors = new Map<string, Anchor>();
  const animated: Animated[] = [];
  const variant = ctx.mission.activeVariant ?? "A";

  // ---------------------------------------------------------------- floor & markings
  const ground = CreateGround("ground", { width: 140, height: 140 }, scene);
  ground.material = groundTexture(kit, "#5d636b", "rgba(255,255,255,0.05)", 140);
  ground.receiveShadows = true;
  ground.isPickable = true;
  paint(kit, 0, -1, 40, 28, "#7a8088", 1, 0.006); // epoxy hall floor
  paint(kit, 0, 4.5, 11, 10, "#8d939b", 1, 0.008); // machine cell floor
  // Green pedestrian walkway from the entrance to the cell.
  paint(kit, 0, -11.5, 2.4, 23, "#2c7a4f", 1, 0.01);
  paint(kit, -1.25, -11.5, 0.12, 23, "#e8f5ec");
  paint(kit, 1.25, -11.5, 0.12, 23, "#e8f5ec");
  paint(kit, -2.5, -12, 3.2, 2.0, "#2c7a4f", 1, 0.011);
  briefingPoint(kit, ctx, -3, -12.6);
  zoneBorder(kit, -5, 5, 0, 9, PALETTE.yellow);
  // Forklift aisle (east) with yellow edge lines and a zebra crossing at the cell entrance.
  paint(kit, 11.5, 2, 7, 26, "#4a4f57", 1, 0.009);
  paint(kit, 8, 2, 0.14, 26, PALETTE.yellow);
  paint(kit, 15, 2, 0.14, 26, PALETTE.yellow);
  paint(kit, 11.5, 5.5, 7, 7, "#5b2a2a", 0.45, 0.012);
  zoneBorder(kit, 8, 15, 2, 9, PALETTE.red);
  for (let x = 5.6; x < 8; x += 0.6) paint(kit, x, 0.4, 0.3, 1.6, "#f2f2ee", 1, 0.013);
  kit.map.push({ kind: "rect", rect: { minX: -5, maxX: 5, minZ: 0, maxZ: 9 }, fill: "rgba(255,194,61,0.12)", stroke: PALETTE.yellow });
  kit.map.push({ kind: "rect", rect: { minX: 8, maxX: 15, minZ: -11, maxZ: 15 }, fill: "rgba(255,194,61,0.08)" });
  hatch(kit, 8, 15, 2, 9, "rgba(232,66,63,0.18)");
  kit.map.push({ kind: "line", pts: [[0, -23], [0, 0]], stroke: "#2fbf71", width: 6 });

  // ---------------------------------------------------------------- hall shell (walls, entrance, roof trusses)
  const wall = (cx: number, cz: number, w: number, d: number) => kit.box(w, HALL.h, d, V(cx, HALL.h / 2, cz), WALL, { collider: true, outline: true });
  wall(-12, HALL.minZ, 16, 0.3);
  wall(12, HALL.minZ, 16, 0.3);
  wall(HALL.minX, (HALL.minZ + HALL.maxZ) / 2, 0.3, HALL.maxZ - HALL.minZ);
  wall(HALL.maxX, (HALL.minZ + HALL.maxZ) / 2, 0.3, HALL.maxZ - HALL.minZ);
  wall(0, HALL.maxZ, 40.3, 0.3);
  kit.box(8, 3.4, 0.3, V(0, HALL.h - 1.7, HALL.minZ), WALL, { outline: true }); // lintel over the door opening
  kit.box(8.2, 0.5, 0.6, V(0, HALL.h - 3.6, HALL.minZ - 0.1), "#5e6773"); // roller-door box
  kit.box(0.4, HALL.h - 3.4, 0.4, V(-4, (HALL.h - 3.4) / 2, HALL.minZ), PALETTE.yellow, { collider: true, outline: true });
  kit.box(0.4, HALL.h - 3.4, 0.4, V(4, (HALL.h - 3.4) / 2, HALL.minZ), PALETTE.yellow, { collider: true, outline: true });
  kit.plate(() => t("world.label.hmGate"), 7.6, 0.75, V(0, HALL.h - 1.2, HALL.minZ - 0.17), Math.PI, { bg: PALETTE.navy, fg: "#fff" });
  kit.sign("mandatory", () => t("world.sign.hmPpe"), V(-5.2, 1.6, HALL.minZ - 0.17), Math.PI);
  kit.sign("warning", () => t("world.sign.hmForklift"), V(5.2, 1.6, HALL.minZ - 0.17), Math.PI);
  // Window band along the side walls.
  for (let z = -14; z < 12; z += 4) {
    kit.box(0.05, 1.4, 3, V(HALL.minX + 0.18, 6.6, z), kit.mat("#9fd3ff", { emissive: 0.6 }), { pickable: false });
    kit.box(0.05, 1.4, 3, V(HALL.maxX - 0.18, 6.6, z), kit.mat("#9fd3ff", { emissive: 0.6 }), { pickable: false });
  }
  // Roof trusses and purlins (open roof keeps the hall bright and the intro camera clear).
  for (let z = -15; z <= 12; z += 6) {
    kit.box(40, 0.35, 0.3, V(0, HALL.h, z), PALETTE.steelDark, { pickable: false });
    for (let x = -18; x <= 18; x += 4) kit.box(0.1, 1.2, 0.1, V(x, HALL.h + 0.6, z), PALETTE.steelDark, { pickable: false });
    kit.box(40, 0.25, 0.25, V(0, HALL.h + 1.2, z), PALETTE.steelDark, { pickable: false });
  }
  for (const x of [-12, -4, 4, 12]) kit.box(0.2, 0.2, 30, V(x, HALL.h + 1.3, -2), PALETTE.steelDark, { pickable: false });
  for (const x of [-12, 0, 12]) for (const z of [-12, -3, 6]) kit.box(2.2, 0.08, 0.5, V(x, HALL.h - 0.1, z), kit.mat("#fff4c2", { glow: true }), { pickable: false });
  kit.map.push({ kind: "line", pts: [[HALL.minX, HALL.minZ], [-4, HALL.minZ]], stroke: "#a9b3bf", width: 4 });
  kit.map.push({ kind: "line", pts: [[4, HALL.minZ], [HALL.maxX, HALL.minZ]], stroke: "#a9b3bf", width: 4 });
  kit.map.push({ kind: "line", pts: [[HALL.minX, HALL.minZ], [HALL.minX, HALL.maxZ], [HALL.maxX, HALL.maxZ], [HALL.maxX, HALL.minZ]], stroke: "#a9b3bf", width: 4 });

  // ---------------------------------------------------------------- shift office + shift lead (Scenes 01–03)
  kit.building({ minX: -13, maxX: -6.5, minZ: -15, maxZ: -9 }, 3.0, "#dfe6ee", { door: { side: "e" }, sign: () => t("world.label.hmShiftOffice"), signColors: { bg: PALETTE.blue, fg: "#fff" }, windows: true });
  infoBoard(kit, () => t("world.label.noticeBoard"), () => [t("world.notice.hm1"), t("world.notice.hm2"), t("world.notice.hm3")], 2.2, 1.5, V(-6.44, 1.6, -10.4), Math.PI / 2, PALETTE.blue);
  supervisorNpc(kit, ctx, anchors, animated, { suit: "#24508f", helmet: PALETTE.blue, vest: PALETTE.yellow });
  kit.building({ minX: 8.5, maxX: 15, minZ: -15, maxZ: -11 }, 3.0, "#c9d3df", { door: { side: "w" }, sign: () => t("world.label.hmToolRoom"), signColors: { bg: PALETTE.navy, fg: "#fff" } });

  // ---------------------------------------------------------------- machine-cell fence (mesh panels with an entrance gap)
  const meshMat = kit.mat("#c7ced8", { alpha: 0.35 });
  const fence = (a: [number, number], b: [number, number]) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const rot = Math.atan2(b[0] - a[0], b[1] - a[1]);
    kit.box(0.03, 1.8, len, V((a[0] + b[0]) / 2, 1.0, (a[1] + b[1]) / 2), meshMat, { rotY: rot, pickable: false });
    kit.box(0.05, 0.06, len, V((a[0] + b[0]) / 2, 1.92, (a[1] + b[1]) / 2), PALETTE.yellow, { rotY: rot, pickable: false });
    const posts = Math.max(2, Math.ceil(len / 1.5) + 1);
    for (let i = 0; i < posts; i++) {
      const f = i / (posts - 1);
      kit.box(0.08, 2.0, 0.08, V(a[0] + (b[0] - a[0]) * f, 1.0, a[1] + (b[1] - a[1]) * f), PALETTE.yellow, { pickable: false });
    }
    kit.colliders.push({ minX: Math.min(a[0], b[0]) - 0.1, maxX: Math.max(a[0], b[0]) + 0.1, minZ: Math.min(a[1], b[1]) - 0.1, maxZ: Math.max(a[1], b[1]) + 0.1 });
    kit.map.push({ kind: "line", pts: [a, b], stroke: PALETTE.yellow, width: 2 });
  };
  fence([-5, 0], [-1.5, 0]);
  fence([1.5, 0], [5, 0]);
  fence([-5, 0], [-5, 9]);
  fence([5, 0], [5, 9]);
  fence([-5, 9], [5, 9]);
  kit.sign("warning", () => t("world.sign.hmMoving"), V(-2.2, 1.55, -0.06), Math.PI, 0.75);
  kit.sign("mandatory", () => t("world.sign.hmGuards"), V(2.2, 1.55, -0.06), Math.PI, 0.75);
  kit.plate(() => t("world.zone.machineCell"), 2.8, 0.4, V(0, 2.4, -0.05), Math.PI, { bg: PALETTE.yellow, fg: "#111" });
  kit.box(0.12, 2.6, 0.12, V(-1.5, 1.3, 0), PALETTE.yellow);
  kit.box(0.12, 2.6, 0.12, V(1.5, 1.3, 0), PALETTE.yellow);

  // ---------------------------------------------------------------- machining centres (Scenes 05–08)
  /** One vertical machining centre. Returns body meshes and the guard-door meshes separately. */
  const machine = (id: string, label: string, cx: number, cz: number) => {
    const w = 3.4;
    const d = 2.2;
    const h = 2.6;
    const zf = cz - d / 2; // front face (south)
    const body: Mesh[] = [
      kit.box(w, h, d, V(cx, h / 2, cz), MACHINE, { shadow: true, outline: true }),
      kit.box(w + 0.04, 0.35, d + 0.04, V(cx, 0.18, cz), "#3b4350"),
      kit.box(w + 0.04, 0.12, d + 0.04, V(cx, h - 0.25, cz), MACHINE_TRIM),
      kit.box(1.0, 0.9, 0.7, V(cx + w / 2 + 0.45, 0.45, cz + 0.4), "#3b4350", { outline: true }), // coolant tank
      kit.box(0.9, 0.5, 1.6, V(cx - w / 2 - 0.4, 0.6, cz + 0.2), PALETTE.steelDark), // chip conveyor
      kit.plate(() => label, 0.7, 0.22, V(cx + 1.15, 1.85, zf - 0.03), Math.PI, { bg: PALETTE.yellow, fg: "#111" }),
    ];
    // Spindle head visible through the window.
    body.push(kit.box(0.5, 0.7, 0.5, V(cx - 0.5, 1.75, cz + 0.2), "#7a8494", { pickable: false }));
    body.push(kit.cyl(0.14, 0.4, V(cx - 0.5, 1.25, cz + 0.2), "#c0c7d2", { pickable: false }));
    // Sliding guard door with window and interlock switch on the frame.
    const door: Mesh[] = [
      kit.box(1.5, 1.7, 0.06, V(cx - 0.5, 1.35, zf - 0.05), MACHINE_TRIM, { outline: true }),
      kit.box(1.1, 0.9, 0.03, V(cx - 0.5, 1.55, zf - 0.09), kit.mat("#9fd3ff", { emissive: 0.35, alpha: 0.55 })),
      kit.box(0.08, 0.5, 0.08, V(cx - 1.18, 1.3, zf - 0.11), "#1b1b1b"), // handle
      kit.box(0.16, 0.24, 0.1, V(cx + 0.36, 1.6, zf - 0.08), PALETTE.yellow, { outline: true }), // interlock switch
    ];
    kit.addCollider(cx, cz, w + 0.2, d + 0.2);
    kit.addCollider(cx + w / 2 + 0.45, cz + 0.4, 1.0, 0.7);
    kit.addCollider(cx - w / 2 - 0.4, cz + 0.2, 0.9, 1.6);
    kit.map.push({ kind: "rect", rect: { minX: cx - w / 2, maxX: cx + w / 2, minZ: cz - d / 2, maxZ: cz + d / 2 }, fill: id === "machine_mc14" ? "#2f7ddc" : "#4a6fa3", stroke: "#fff", label });
    return { body, door, zf, top: h };
  };
  const mc14 = machine("machine_mc14", "MC-14", -1.2, 3.5);
  const mc15 = machine("machine_mc15", "MC-15", -1.2, 6.9);
  tagAnchor(anchors, "machine_mc14", "interactable", V(-1.2, 1.4, 3.5), mc14.body);
  tagAnchor(anchors, "machine_mc15", "interactable", V(-1.2, 1.4, 6.9), [...mc15.body, ...mc15.door]);
  // MC-14 interlock: the maintenance override key is still inserted (variant A/C) — drawn as a red key tag.
  const switchX = -1.2 + 0.36;
  const keyMeshes = variant === "B" ? [] : [kit.box(0.05, 0.16, 0.03, V(switchX, 1.48, mc14.zf - 0.16), PALETTE.red), kit.box(0.12, 0.08, 0.02, V(switchX, 1.36, mc14.zf - 0.17), PALETTE.red)];
  tagAnchor(anchors, "guard_door", "interactable", V(-1.5, 1.4, mc14.zf), [...mc14.door, ...keyMeshes]);

  // Stack light on MC-14 (amber flashing).
  const stackX = 0.3;
  const stackZ = 2.75;
  const stack: Mesh[] = [kit.cyl(0.06, 0.3, V(stackX, mc14.top + 0.15, stackZ), "#333")];
  const ambMat = new StandardMaterial("stackAmber", scene);
  ambMat.diffuseColor = Color3.FromHexString("#ffb300");
  ambMat.emissiveColor = Color3.FromHexString("#ff9a00");
  ambMat.alpha = 0.92;
  const segs: [string, number][] = [["#e8423f", 0.42], ["#ffb300", 0.62], ["#2fbf71", 0.82]];
  for (const [col, dy] of segs) {
    const mat = col === "#ffb300" ? ambMat : kit.mat(col, { emissive: 0.25, alpha: 0.85 });
    stack.push(kit.cyl(0.16, 0.18, V(stackX, mc14.top + dy, stackZ), mat, { tess: 16 }));
  }
  stack.forEach((m) => kit.outline(m, 0.012));
  tagAnchor(anchors, "light_tower", "interactable", V(stackX, mc14.top + 0.62, stackZ), stack);
  animated.push({
    update: (_dt, time) => {
      const pulse = 0.35 + 0.65 * Math.max(0, Math.sin(time * 6));
      ambMat.emissiveColor.set(1 * pulse, 0.65 * pulse, 0);
    },
  });

  // ---------------------------------------------------------------- HMI pedestal (status) + E-stop station
  const hp = V(3.3, 0, 2.0);
  const hmiHeading = -Math.PI * 0.75;
  const hmiBody = kit.box(0.7, 1.5, 0.3, V(hp.x, 0.75, hp.z), "#3b4350", { rotY: hmiHeading, collider: true, outline: true, shadow: true });
  const hmiScreen = kit.label(0.6, 0.48, V(hp.x - Math.sin(hmiHeading) * -0.16, 1.15, hp.z - Math.cos(hmiHeading) * -0.16), hmiHeading, (c, w, h) => {
    c.fillStyle = "#06121f";
    c.fillRect(0, 0, w, h);
    c.fillStyle = "#7cc4ff";
    c.font = `700 ${h * 0.12}px monospace`;
    c.fillText("MC-14", w * 0.06, h * 0.17);
    c.font = langFont(700, h * 0.095);
    c.fillStyle = "#3ddc84";
    c.fillText(t("world.panel.hmMode"), w * 0.06, h * 0.38, w * 0.88);
    c.fillText(t("world.panel.hmGuard"), w * 0.06, h * 0.56, w * 0.88);
    c.fillStyle = variant === "B" ? "#3ddc84" : "#ffb300";
    c.fillText(variant === "B" ? t("world.panel.hmInterlockOk") : t("world.panel.hmInterlock"), w * 0.06, h * 0.74, w * 0.88);
    c.fillStyle = "#9fb3cf";
    c.font = langFont(500, h * 0.07);
    c.fillText(t("world.panel.trainingOnly"), w * 0.06, h * 0.92, w * 0.88);
  });
  tagAnchor(anchors, "hmi_panel", "interactable", V(hp.x, 1.15, hp.z), [hmiBody, hmiScreen]);

  const es = [
    kit.box(0.12, 1.2, 0.12, V(2.7, 0.6, 4.7), PALETTE.steelDark),
    kit.box(0.42, 0.5, 0.24, V(2.7, 1.35, 4.7), PALETTE.yellow, { outline: true }),
    kit.cyl(0.16, 0.08, V(2.62, 1.45, 4.56), PALETTE.red, { rotX: Math.PI / 2, outline: true }),
    kit.cyl(0.08, 0.06, V(2.82, 1.25, 4.57), "#111", { rotX: Math.PI / 2 }),
  ];
  kit.addCollider(2.7, 4.7, 0.5, 0.4);
  tagAnchor(anchors, "estop_station", "interactable", V(2.7, 1.35, 4.7), es);

  // ---------------------------------------------------------------- documents pod, checklist board, safety board
  docsShelter(kit, ctx, anchors, { title: () => t("world.label.hmDocsDesk"), roof: PALETTE.blue, deskTop: "#8a96a8" });
  safetyBoard(kit, ctx, anchors, PALETTE.blue);
  kit.cyl(0.18, 0.55, V(6.8, 0.3, -2.0), PALETTE.red, { outline: true });

  // ---------------------------------------------------------------- forklift crossing + aisle (restricted for pedestrians)
  const fc: Mesh[] = [
    kit.cyl(0.1, 2.2, V(6.9, 1.1, 1.5), PALETTE.steelDark),
    kit.sign("warning", () => t("world.sign.hmForklift"), V(6.9, 1.9, 1.44), Math.PI, 0.6),
    kit.cyl(0.22, 1.0, V(5.4, 0.5, 1.4), PALETTE.yellow, { outline: true }), // bollards
    kit.cyl(0.22, 1.0, V(5.4, 0.5, -0.6), PALETTE.yellow, { outline: true }),
  ];
  kit.circles.push({ x: 6.9, z: 1.5, r: 0.12 }, { x: 5.4, z: 1.4, r: 0.15 }, { x: 5.4, z: -0.6, r: 0.15 });
  tagAnchor(anchors, "forklift_crossing", "interactable", V(6.9, 1.6, 1.5), fc);
  for (const [x, z] of [[8, 2], [15, 2], [8, 9], [15, 9], [11.5, 2], [11.5, 9]] as const) kit.box(0.1, 1.0, 0.1, V(x, 0.5, z), "#e8e8e8");
  kit.sign("prohibition", () => t("world.sign.hmForklift"), V(7.94, 1.3, 4.0), -Math.PI / 2, 0.7);

  // Forklift driving up and down the aisle with a pallet.
  const fk = new TransformNode("forklift", scene);
  const fkParts = [
    kit.box(1.2, 0.8, 2.0, V(0, 0.6, 0), PALETTE.orange, { parent: fk, outline: true, pickable: false }),
    kit.box(1.2, 0.6, 0.6, V(0, 1.2, 0.6), "#333", { parent: fk, pickable: false }), // counterweight
    kit.box(1.1, 0.06, 1.8, V(0, 2.2, 0.1), "#333", { parent: fk, pickable: false }), // roof guard
    kit.box(0.08, 2.0, 0.08, V(-0.5, 1.2, -0.6), "#333", { parent: fk, pickable: false }),
    kit.box(0.08, 2.0, 0.08, V(0.5, 1.2, -0.6), "#333", { parent: fk, pickable: false }),
    kit.box(0.1, 2.4, 0.1, V(-0.3, 1.2, -1.15), "#444", { parent: fk, pickable: false }), // mast
    kit.box(0.1, 2.4, 0.1, V(0.3, 1.2, -1.15), "#444", { parent: fk, pickable: false }),
    kit.box(1.1, 0.14, 1.0, V(0, 0.35, -1.75), "#a87a45", { parent: fk, pickable: false }), // pallet
    kit.box(1.0, 0.7, 0.9, V(0, 0.78, -1.75), "#c49a5c", { parent: fk, outline: true, pickable: false }),
  ];
  for (const [x, z] of [[-0.6, -0.6], [0.6, -0.6], [-0.6, 0.6], [0.6, 0.6]] as const) fkParts.push(kit.cyl(0.42, 0.22, V(x, 0.22, z), "#1b1b1b", { parent: fk, rotZ: Math.PI / 2, pickable: false }));
  fk.position.set(11.5, 0, 5);
  let fkDir = 1;
  let fkZ = 5;
  animated.push({
    update: (dt) => {
      fkZ += fkDir * dt * 1.4;
      if (fkZ > 10.5 || fkZ < -7) fkDir *= -1;
      fk.position.z = fkZ;
      fk.rotation.y = fkDir > 0 ? Math.PI : 0;
    },
  });

  // ---------------------------------------------------------------- racking (east wall)
  for (let z = -8; z <= 11; z += 2.7) {
    for (const x of [16.6, 18.8]) kit.box(0.12, 6, 0.12, V(x, 3, z), PALETTE.orange, { pickable: false });
  }
  for (const y of [0.15, 2.0, 3.9]) {
    for (const x of [16.6, 18.8]) kit.box(0.1, 0.16, 19.2, V(x, y + 0.08, 1.5), PALETTE.blue, { pickable: false });
    for (let z = -7.2; z < 11; z += 1.35) kit.box(1.9, 0.8, 1.1, V(17.7, y + 0.6, z), (Math.round(z * 3) % 2 === 0 ? "#c49a5c" : "#8fb3d9"), { pickable: false });
  }
  kit.colliders.push({ minX: 16.4, maxX: 19.9, minZ: -8.2, maxZ: 11.2 });
  kit.map.push({ kind: "rect", rect: { minX: 16.4, maxX: 19.1, minZ: -8.2, maxZ: 11.2 }, fill: "#45607e", stroke: "#8aa0bf" });

  // ---------------------------------------------------------------- conveyor line and lathes (west)
  const convZ = 5;
  for (let x = -17; x <= -8; x += 1.5) kit.box(0.1, 0.8, 1.0, V(x, 0.4, convZ), PALETTE.steelDark, { pickable: false });
  kit.box(9.4, 0.12, 1.0, V(-12.5, 0.86, convZ), "#2b2f36", { pickable: false });
  kit.colliders.push({ minX: -17.3, maxX: -7.8, minZ: convZ - 0.55, maxZ: convZ + 0.55 });
  const parts: Mesh[] = [];
  for (let i = 0; i < 6; i++) parts.push(kit.box(0.5, 0.35, 0.6, V(-17 + i * 1.6, 1.1, convZ), i % 2 ? "#9aa3ad" : "#c49a5c", { pickable: false }));
  animated.push({
    update: (dt) => {
      for (const p of parts) {
        p.position.x += dt * 0.6;
        if (p.position.x > -8.2) p.position.x = -17;
      }
    },
  });
  for (const z of [-4, 0.5]) {
    kit.box(3.6, 1.1, 1.0, V(-12, 0.55, z), "#5e7fa3", { collider: true, outline: true });
    kit.box(1.0, 0.8, 0.9, V(-13.4, 1.45, z), "#4b6584", { outline: true });
    kit.cyl(0.3, 2.2, V(-11.7, 1.25, z), "#c0c7d2", { rotZ: Math.PI / 2 });
  }
  kit.map.push({ kind: "rect", rect: { minX: -17.3, maxX: -7.8, minZ: convZ - 0.5, maxZ: convZ + 0.5 }, fill: "#3b4350" });

  // ---------------------------------------------------------------- overhead crane
  for (const x of [-19.4, 19.4]) kit.box(0.4, 0.5, 29.5, V(x, 7.4, -2), "#f0b429", { pickable: false });
  const bridge = new TransformNode("craneBridge", scene);
  kit.box(38.8, 0.6, 0.7, V(0, 7.8, 0), "#f0b429", { parent: bridge, outline: true, pickable: false });
  kit.box(1.2, 0.8, 1.2, V(-8, 7.2, 0), "#333", { parent: bridge, pickable: false });
  kit.box(0.04, 3.4, 0.04, V(-8, 5.1, 0), "#222", { parent: bridge, pickable: false });
  kit.box(0.5, 0.4, 0.3, V(-8, 3.3, 0), PALETTE.yellow, { parent: bridge, outline: true, pickable: false });
  animated.push({ update: (_dt, time) => (bridge.position.z = -6 + 8 * Math.sin(time * 0.05)) });

  // ---------------------------------------------------------------- outdoor yard (spawn area)
  paint(kit, 0, -21, 30, 8, "#3a3f47", 1, 0.007);
  for (const [x, z] of [[-9, -21], [9, -21]] as const) kit.lightPole(x, z);
  kit.box(2.4, 1.3, 1.2, V(-12, 0.65, -21), "#2f6db5", { collider: true, outline: true }); // skip
  for (let i = 0; i < 3; i++) kit.box(1.2, 0.14, 1.0, V(10 + i * 1.4, 0.07, -21.5), "#a87a45", { collider: true });

  return {
    id: "factory",
    bounds: { minX: -19.5, maxX: 19.5, minZ: -23.5, maxZ: 12.5 },
    colliders: kit.colliders,
    circles: kit.circles,
    map: kit.map,
    anchors,
    update: (dt, time, player) => animated.forEach((a) => a.update(dt, time, player)),
    relabel: () => kit.relabel(),
    shadowCasters: kit.shadowCasters,
  };
}
