"use client";

import { useState, useCallback } from "react";
import {
  DndContext,
  DragOverlay,
  useSensor,
  useSensors,
  PointerSensor,
  type DragStartEvent,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useAppStore } from "@/stores/app";
import { getExpertColor, getExpertLabel, cn } from "@/lib/utils";
import type { AgentNode, AgentEdge, AgentFlow, ExpertName } from "@/types";
import {
  Puzzle,
  Plus,
  Trash2,
  Save,
  Play,
  GripVertical,
  Zap,
  GitBranch,
  MessageSquare,
  ArrowRight,
  Check,
  Loader2,
} from "lucide-react";

const EXPERT_TEMPLATES: { type: ExpertName; label: string; icon: string }[] = [
  { type: "executive_assistant", label: "Executive Assistant", icon: "👔" },
  { type: "logistics", label: "Logistics Agent", icon: "🚚" },
  { type: "data_analysis", label: "Data Analysis", icon: "📊" },
  { type: "risk_compliance", label: "Risk & Compliance", icon: "🛡️" },
  { type: "strategic_planning", label: "Strategic Planning", icon: "🎯" },
];

const NODE_TEMPLATES = [
  { type: "trigger" as const, label: "Trigger", icon: <Zap className="h-4 w-4" />, color: "#10b981" },
  { type: "condition" as const, label: "Condition", icon: <GitBranch className="h-4 w-4" />, color: "#f59e0b" },
  { type: "action" as const, label: "Action", icon: <MessageSquare className="h-4 w-4" />, color: "#3b82f6" },
];

const DEFAULT_NODES: AgentNode[] = [
  { id: "trigger-1", type: "trigger", label: "Incoming Signal", config: {}, position: { x: 50, y: 200 } },
  { id: "expert-1", type: "expert", expert: "data_analysis", label: "Data Analysis", config: { affinity_threshold: 0.3 }, position: { x: 250, y: 120 } },
  { id: "expert-2", type: "expert", expert: "logistics", label: "Logistics", config: { affinity_threshold: 0.3 }, position: { x: 250, y: 280 } },
  { id: "condition-1", type: "condition", label: "Risk > 0.7?", config: { field: "risk_score", operator: ">", value: 0.7 }, position: { x: 480, y: 200 } },
  { id: "expert-3", type: "expert", expert: "risk_compliance", label: "Risk Agent", config: {}, position: { x: 680, y: 120 } },
  { id: "action-1", type: "action", label: "Send Alert", config: { channel: "email" }, position: { x: 680, y: 280 } },
];

const DEFAULT_EDGES: AgentEdge[] = [
  { id: "e1", source: "trigger-1", target: "expert-1" },
  { id: "e2", source: "trigger-1", target: "expert-2" },
  { id: "e3", source: "expert-1", target: "condition-1" },
  { id: "e4", source: "expert-2", target: "condition-1" },
  { id: "e5", source: "condition-1", target: "expert-3", label: "Yes" },
  { id: "e6", source: "condition-1", target: "action-1", label: "No" },
];

function SortableNodeItem({
  node,
  isSelected,
  onSelect,
}: {
  node: AgentNode;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: node.id,
  });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    left: node.position.x,
    top: node.position.y,
  };

  const getNodeColor = () => {
    if (node.type === "expert" && node.expert) return getExpertColor(node.expert);
    if (node.type === "trigger") return "#10b981";
    if (node.type === "condition") return "#f59e0b";
    if (node.type === "action") return "#3b82f6";
    return "#627d98";
  };

  const getNodeIcon = () => {
    if (node.type === "trigger") return <Zap className="h-5 w-5" />;
    if (node.type === "condition") return <GitBranch className="h-5 w-5" />;
    if (node.type === "action") return <MessageSquare className="h-5 w-5" />;
    const template = EXPERT_TEMPLATES.find((t) => t.type === node.expert);
    return <span className="text-lg">{template?.icon || "🤖"}</span>;
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      onClick={onSelect}
      className={cn(
        "absolute flex h-[60px] w-[150px] cursor-grab flex-col items-center justify-center rounded-xl border-2 bg-white shadow-sm transition-shadow hover:shadow-md active:cursor-grabbing",
        isSelected && "ring-2 ring-phoenix-300 ring-offset-2",
        isDragging && "z-50 opacity-80 shadow-lg"
      )}
    >
      <div
        {...attributes}
        {...listeners}
        className="absolute -left-1 -top-1 flex h-5 w-5 cursor-grab items-center justify-center rounded bg-navy-100 hover:bg-navy-200"
      >
        <GripVertical className="h-3 w-3 text-navy-500" />
      </div>
      <div
        className="absolute inset-0 rounded-xl"
        style={{ borderColor: getNodeColor() }}
      />
      <div className="flex items-center gap-1.5">
        {getNodeIcon()}
        <span className="max-w-[80px] truncate text-xs font-semibold text-navy-900">
          {node.label}
        </span>
      </div>
      <span className="mt-0.5 text-[10px] text-navy-400">{node.type}</span>
    </div>
  );
}

function FlowCanvas({
  nodes,
  edges,
  selectedNode,
  onSelectNode,
}: {
  nodes: AgentNode[];
  edges: AgentEdge[];
  selectedNode: string | null;
  onSelectNode: (id: string | null) => void;
}) {
  return (
    <div className="relative h-[500px] overflow-hidden rounded-xl border border-navy-200 bg-[#fafbfc]">
      <svg className="absolute inset-0 h-full w-full" style={{ zIndex: 0 }}>
        <defs>
          <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
            <polygon points="0 0, 10 3.5, 0 7" fill="#9fb3c8" />
          </marker>
        </defs>
        {edges.map((edge) => {
          const source = nodes.find((n) => n.id === edge.source);
          const target = nodes.find((n) => n.id === edge.target);
          if (!source || !target) return null;
          const sx = source.position.x + 75;
          const sy = source.position.y + 30;
          const tx = target.position.x;
          const ty = target.position.y + 30;
          const mx = (sx + tx) / 2;
          return (
            <g key={edge.id}>
              <path
                d={`M${sx},${sy} C${mx},${sy} ${mx},${ty} ${tx},${ty}`}
                fill="none"
                stroke="#9fb3c8"
                strokeWidth="2"
                strokeDasharray={edge.condition ? "5,5" : "none"}
                markerEnd="url(#arrowhead)"
              />
              {edge.label && (
                <text x={mx} y={Math.min(sy, ty) - 8} textAnchor="middle" className="fill-navy-500 text-[10px] font-medium">
                  {edge.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>

      <SortableContext items={nodes.map((n) => n.id)} strategy={verticalListSortingStrategy}>
        {nodes.map((node) => (
          <SortableNodeItem
            key={node.id}
            node={node}
            isSelected={node.id === selectedNode}
            onSelect={() => onSelectNode(node.id === selectedNode ? null : node.id)}
          />
        ))}
      </SortableContext>
    </div>
  );
}

function NodeProperties({
  node,
  onUpdate,
  onDelete,
}: {
  node: AgentNode;
  onUpdate: (node: AgentNode) => void;
  onDelete: (id: string) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Node Properties</CardTitle>
        <button onClick={() => onDelete(node.id)} className="rounded p-1 text-navy-400 hover:bg-red-50 hover:text-red-600 transition-colors">
          <Trash2 className="h-4 w-4" />
        </button>
      </CardHeader>
      <div className="space-y-3">
        <div>
          <label className="text-xs font-medium text-navy-500">Label</label>
          <input
            value={node.label}
            onChange={(e) => onUpdate({ ...node, label: e.target.value })}
            className="mt-1 w-full rounded-lg border border-navy-200 px-3 py-1.5 text-sm focus:border-phoenix-300 focus:outline-none"
          />
        </div>
        <div>
          <label className="text-xs font-medium text-navy-500">Type</label>
          <div className="mt-1"><Badge variant="default" size="sm">{node.type}</Badge></div>
        </div>
        {node.type === "expert" && node.expert && (
          <div>
            <label className="text-xs font-medium text-navy-500">Expert</label>
            <div className="mt-1 flex items-center gap-2">
              <span className="h-3 w-3 rounded-full" style={{ backgroundColor: getExpertColor(node.expert) }} />
              <span className="text-sm text-navy-900">{getExpertLabel(node.expert)}</span>
            </div>
          </div>
        )}
        {node.type === "condition" && (
          <div className="space-y-2">
            <div>
              <label className="text-xs font-medium text-navy-500">Field</label>
              <input
                value={(node.config.field as string) || ""}
                onChange={(e) => onUpdate({ ...node, config: { ...node.config, field: e.target.value } })}
                className="mt-1 w-full rounded-lg border border-navy-200 px-3 py-1.5 text-sm focus:outline-none"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-xs font-medium text-navy-500">Operator</label>
                <select
                  value={(node.config.operator as string) || ">"}
                  onChange={(e) => onUpdate({ ...node, config: { ...node.config, operator: e.target.value } })}
                  className="mt-1 w-full rounded-lg border border-navy-200 px-2 py-1.5 text-sm focus:outline-none"
                >
                  <option value=">">&gt;</option>
                  <option value="<">&lt;</option>
                  <option value=">=">&gt;=</option>
                  <option value="==">==</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-navy-500">Value</label>
                <input
                  value={(node.config.value as string) || ""}
                  onChange={(e) => onUpdate({ ...node, config: { ...node.config, value: e.target.value } })}
                  className="mt-1 w-full rounded-lg border border-navy-200 px-3 py-1.5 text-sm focus:outline-none"
                />
              </div>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}

export function AgentBuilder() {
  const { tenantId, saveFlow } = useAppStore();
  const [nodes, setNodes] = useState<AgentNode[]>(DEFAULT_NODES);
  const [edges] = useState<AgentEdge[]>(DEFAULT_EDGES);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [flowName, setFlowName] = useState("Logistics Risk Pipeline");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [running, setRunning] = useState(false);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } })
  );

  const handleDragStart = useCallback((_event: DragStartEvent) => {
    // Visual feedback handled by isDragging state in SortableNodeItem
  }, []);

  const handleDragEnd = useCallback((event: DragEndEvent) => {
    const { active, delta } = event;
    setNodes((prev) =>
      prev.map((n) =>
        n.id === active.id
          ? { ...n, position: { x: n.position.x + delta.x, y: n.position.y + delta.y } }
          : n
      )
    );
  }, []);

  const handleAddExpert = (expertType: string) => {
    const newNode: AgentNode = {
      id: `expert-${Date.now()}`,
      type: "expert",
      expert: expertType as ExpertName,
      label: getExpertLabel(expertType),
      config: { affinity_threshold: 0.3 },
      position: { x: 250 + Math.random() * 200, y: 120 + Math.random() * 200 },
    };
    setNodes((prev) => [...prev, newNode]);
  };

  const handleUpdateNode = useCallback((updated: AgentNode) => {
    setNodes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
  }, []);

  const handleDeleteNode = useCallback((id: string) => {
    setNodes((prev) => prev.filter((n) => n.id !== id));
    setSelectedNode(null);
  }, []);

  const handleSave = async () => {
    setSaving(true);
    const flow: AgentFlow = {
      id: `flow-${Date.now()}`,
      name: flowName,
      nodes,
      edges,
      tenant_id: tenantId,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    saveFlow(flow);
    await new Promise((r) => setTimeout(r, 500));
    setSaving(false);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const handleRun = async () => {
    setRunning(true);
    // Simulate flow execution
    await new Promise((r) => setTimeout(r, 2000));
    setRunning(false);
  };

  const selected = nodes.find((n) => n.id === selectedNode);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Agent Builder</h1>
          <p className="text-sm text-navy-500">Design custom agent workflows with drag-and-drop</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSave}
            disabled={saving}
            className="flex items-center gap-2 rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-600 hover:bg-navy-50 disabled:opacity-50 transition-colors"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : saved ? <Check className="h-4 w-4 text-green-600" /> : <Save className="h-4 w-4" />}
            {saved ? "Saved!" : "Save Flow"}
          </button>
          <button
            onClick={handleRun}
            disabled={running}
            className="flex items-center gap-2 rounded-lg bg-phoenix-600 px-3 py-2 text-sm font-medium text-white hover:bg-phoenix-700 disabled:opacity-50 transition-colors"
          >
            {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {running ? "Running..." : "Run Flow"}
          </button>
        </div>
      </div>

      <DndContext sensors={sensors} onDragStart={handleDragStart} onDragEnd={handleDragEnd}>
        <div className="grid grid-cols-4 gap-6">
          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Flow Name</CardTitle>
              </CardHeader>
              <input
                value={flowName}
                onChange={(e) => setFlowName(e.target.value)}
                className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-phoenix-300 focus:outline-none"
              />
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm flex items-center gap-2">
                  <Puzzle className="h-4 w-4 text-phoenix-600" />
                  Expert Agents
                </CardTitle>
              </CardHeader>
              <div className="space-y-2">
                {EXPERT_TEMPLATES.map((t) => (
                  <button
                    key={t.type}
                    onClick={() => handleAddExpert(t.type)}
                    className="flex w-full items-center gap-3 rounded-lg border border-navy-100 p-2.5 text-left transition-all hover:border-navy-200 hover:bg-navy-50"
                  >
                    <span className="text-lg">{t.icon}</span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-navy-900 truncate">{t.label}</p>
                    </div>
                    <Plus className="h-4 w-4 text-navy-400" />
                  </button>
                ))}
              </div>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Flow Nodes</CardTitle>
              </CardHeader>
              <div className="space-y-2">
                {NODE_TEMPLATES.map((t) => (
                  <div key={t.type} className="flex items-center gap-2 rounded-lg border border-navy-100 p-2 text-sm">
                    <span style={{ color: t.color }}>{t.icon}</span>
                    <span className="text-navy-700">{t.label}</span>
                  </div>
                ))}
              </div>
            </Card>

            {selected && (
              <NodeProperties
                node={selected}
                onUpdate={handleUpdateNode}
                onDelete={handleDeleteNode}
              />
            )}
          </div>

          <div className="col-span-3 space-y-4">
            <Card padding="none">
              <div className="flex items-center justify-between border-b border-navy-100 px-4 py-3">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-navy-900">{flowName}</h3>
                  <Badge variant="default" size="sm">{nodes.length} nodes</Badge>
                  <Badge variant="info" size="sm">{edges.length} connections</Badge>
                </div>
                <div className="flex items-center gap-1 text-xs text-navy-400">
                  <GripVertical className="h-3 w-3" />
                  Drag nodes to reposition
                </div>
              </div>
              <div className="p-4">
                <FlowCanvas
                  nodes={nodes}
                  edges={edges}
                  selectedNode={selectedNode}
                  onSelectNode={setSelectedNode}
                />
              </div>
            </Card>

            <div className="grid grid-cols-3 gap-4">
              <Card>
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-green-100 text-green-600">
                    <Zap className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-xs text-navy-400">Trigger</p>
                    <p className="text-sm font-medium text-navy-900">Incoming Signal</p>
                  </div>
                </div>
              </Card>
              <Card>
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-purple-100 text-purple-600">
                    <GitBranch className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-xs text-navy-400">Conditions</p>
                    <p className="text-sm font-medium text-navy-900">{nodes.filter((n) => n.type === "condition").length} rules</p>
                  </div>
                </div>
              </Card>
              <Card>
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-100 text-blue-600">
                    <ArrowRight className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-xs text-navy-400">Outputs</p>
                    <p className="text-sm font-medium text-navy-900">{nodes.filter((n) => n.type === "action").length} actions</p>
                  </div>
                </div>
              </Card>
            </div>
          </div>
        </div>
      </DndContext>
    </div>
  );
}
