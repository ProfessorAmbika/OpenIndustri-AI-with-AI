// Shared building blocks used by more than one world: the supervisor NPC,
// the briefing point, the documents desk and the evidence checklist board.
// They read ids and text from the mission so every world stays data-driven.
import { Mesh, Vector3 } from "../babylon";
import { Kit, PALETTE, langFont } from "./kit";
import { infoBoard, tagAnchor } from "./petrochem";
import type { Anchor, WorldContext } from "./types";

const V = (x: number, y: number, z: number) => new Vector3(x, y, z);

export type Animated = { update: (dt: number, time: number, player: Vector3) => void };

/** The mission's first NPC (id "supervisor"), idling and turning towards a nearby player. */
export function supervisorNpc(kit: Kit, ctx: WorldContext, anchors: Map<string, Anchor>, animated: Animated[], colors: { suit: string; helmet: string; vest: string }): void {
  const npcDef = ctx.mission.npcs.find((n) => n.id === "supervisor");
  if (!npcDef) return;
  const npc = kit.character(colors, V(npcDef.x, 0, npcDef.z), (npcDef.heading * Math.PI) / 180);
  tagAnchor(anchors, npcDef.id, "npc", V(npcDef.x, 1.6, npcDef.z), npc.meshes);
  kit.addCollider(npcDef.x, npcDef.z, 0.7, 0.7);
  const tagPlate = kit.plate(() => ctx.t(npcDef.nameKey), 1.4, 0.26, V(0, 2.35, 0), 0, { bg: PALETTE.navy, fg: "#fff" }, { pickable: false });
  tagPlate.parent = npc.root;
  tagPlate.billboardMode = Mesh.BILLBOARDMODE_Y;
  const baseHeading = (npcDef.heading * Math.PI) / 180;
  animated.push({
    update: (dt, time, player) => {
      npc.root.position.y = Math.sin(time * 2) * 0.01;
      npc.armR.rotation.x = Math.sin(time * 1.3) * 0.08;
      const dx = player.x - npc.root.position.x;
      const dz = player.z - npc.root.position.z;
      const target = Math.hypot(dx, dz) < 6 ? Math.atan2(dx, dz) : baseHeading;
      let diff = target - npc.root.rotation.y;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      npc.root.rotation.y += diff * Math.min(1, dt * 3);
    },
  });
}

/** Green circular "BRIEFING POINT" floor marking. */
export function briefingPoint(kit: Kit, ctx: WorldContext, x: number, z: number): void {
  const bp = kit.label(2.6, 2.6, V(x, 0.02, z), 0, (c, w, h) => {
    c.strokeStyle = PALETTE.green;
    c.lineWidth = w * 0.05;
    c.beginPath();
    c.arc(w / 2, h / 2, w * 0.42, 0, Math.PI * 2);
    c.stroke();
    c.fillStyle = PALETTE.green;
    c.textAlign = "center";
    c.font = langFont(900, h * 0.11);
    c.fillText(ctx.t("world.label.briefingPoint"), w / 2, h * 0.55, w * 0.8);
  }, { pickable: false });
  bp.rotation.set(Math.PI / 2, 0, 0);
}

/**
 * Canopy with the documents desk ("work_docs") and the evidence checklist board
 * ("checklist_station"), placed at the work-area entrance like in the petrochem world.
 */
export function docsShelter(kit: Kit, ctx: WorldContext, anchors: Map<string, Anchor>, opts: { title: () => string; roof: string; deskTop: string }): void {
  for (const [x, z] of [[2.3, -2.7], [6.5, -2.7], [2.3, -0.4], [6.5, -0.4]] as const) kit.box(0.12, 2.7, 0.12, V(x, 1.35, z), PALETTE.steelDark, { collider: true });
  kit.box(4.6, 0.12, 2.7, V(4.4, 2.76, -1.55), opts.roof, { outline: true });
  kit.plate(opts.title, 2.6, 0.38, V(4.4, 2.5, -2.82), Math.PI, { bg: opts.roof, fg: "#111" });
  const desk = [
    kit.box(1.5, 0.08, 0.75, V(3.4, 0.86, -1.4), opts.deskTop, { outline: true }),
    kit.box(0.08, 0.82, 0.7, V(2.72, 0.41, -1.4), "#5e6773"),
    kit.box(0.08, 0.82, 0.7, V(4.08, 0.41, -1.4), "#5e6773"),
    kit.box(0.42, 0.03, 0.32, V(3.2, 0.92, -1.45), "#f2f2ee", { rotY: 0.15 }),
    kit.box(0.42, 0.03, 0.32, V(3.66, 0.92, -1.35), "#f2f2ee", { rotY: -0.1 }),
    kit.box(0.34, 0.06, 0.26, V(3.45, 0.95, -1.6), PALETTE.blue, { rotY: 0.05, outline: true }),
  ];
  kit.addCollider(3.4, -1.4, 1.5, 0.75);
  tagAnchor(anchors, "work_docs", "interactable", V(3.4, 0.95, -1.4), desk);

  const st = ctx.mission.interactables.find((i) => i.id === "checklist_station");
  const stationPos = V(5.6, 0, -1.0);
  const station = [
    kit.box(0.08, 1.1, 0.08, V(stationPos.x - 0.5, 0.55, stationPos.z), PALETTE.steelDark),
    kit.box(0.08, 1.1, 0.08, V(stationPos.x + 0.5, 0.55, stationPos.z), PALETTE.steelDark),
    kit.box(1.2, 0.9, 0.06, V(stationPos.x, 1.45, stationPos.z), PALETTE.navy, { outline: true }),
    infoBoard(kit, () => ctx.t(st?.nameKey ?? "world.obj.checklistStation.name"), () => ctx.mission.evidence.map((e) => ctx.t(e.labelKey)), 1.1, 0.8, V(stationPos.x, 1.45, stationPos.z - 0.04), Math.PI, PALETTE.orange),
  ];
  kit.addCollider(stationPos.x, stationPos.z, 1.2, 0.2);
  tagAnchor(anchors, "checklist_station", "interactable", V(stationPos.x, 1.4, stationPos.z), station);
  kit.map.push({ kind: "rect", rect: { minX: 2.3, maxX: 6.5, minZ: -2.7, maxZ: -0.4 }, fill: "rgba(255,122,26,0.35)", stroke: PALETTE.orange });
}

/** Two-post information board ("safety_board") at the left of the work-area entrance. */
export function safetyBoard(kit: Kit, ctx: WorldContext, anchors: Map<string, Anchor>, accent = PALETTE.green): void {
  const it = ctx.mission.interactables.find((i) => i.id === "safety_board");
  if (!it) return;
  const p = V(-3.0, 0, -1.0);
  const board = [
    kit.box(0.08, 1.9, 0.08, V(p.x - 0.85, 0.95, p.z), PALETTE.steelDark),
    kit.box(0.08, 1.9, 0.08, V(p.x + 0.85, 0.95, p.z), PALETTE.steelDark),
    infoBoard(kit, () => ctx.t(it.nameKey), () => it.detailKeys.map((k) => ctx.t(k)), 1.8, 1.25, V(p.x, 1.45, p.z - 0.05), Math.PI, accent),
  ];
  kit.addCollider(p.x, p.z, 1.9, 0.2);
  tagAnchor(anchors, "safety_board", "interactable", V(p.x, 1.45, p.z), board);
}

/** Painted rectangle on the minimap + ground for the restricted zone, with a red border. */
export function hatch(kit: Kit, minX: number, maxX: number, minZ: number, maxZ: number, color: string): void {
  kit.map.push({ kind: "rect", rect: { minX, maxX, minZ, maxZ }, fill: color, stroke: PALETTE.red });
}
