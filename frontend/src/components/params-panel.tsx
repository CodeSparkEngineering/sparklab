"use client";
import { useEffect, useState } from "react";
import { Slider } from "@/components/ui/slider";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent } from "@/components/ui/card";
import { Printer, Cog, Sliders } from "lucide-react";
import { useApp } from "@/lib/store";
import { fetchPrinters, type Printer as PrinterT } from "@/lib/api";

export function ParamsPanel() {
  const { params, setParams } = useApp();
  const [printers, setPrinters] = useState<PrinterT[]>([]);
  const [presetId, setPresetId] = useState<string>("p1s");

  useEffect(() => {
    fetchPrinters().then(setPrinters).catch(() => setPrinters([]));
  }, []);

  const onPreset = (id: string) => {
    setPresetId(id);
    const p = printers.find((x) => x.id === id);
    if (p) setParams({ printer_x: p.x, printer_y: p.y, printer_z: p.z });
  };

  return (
    <Card className="overflow-hidden">
      <CardContent className="p-5 md:p-6 space-y-6">
        {/* IMPRESSORA */}
        <Section icon={<Printer className="h-4 w-4" />} title="Impressora">
          <div>
            <Label className="text-xs">Preset</Label>
            <Select value={presetId} onValueChange={onPreset}>
              <SelectTrigger className="mt-1">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {printers.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.name}  ({p.x} × {p.y} × {p.z} mm)
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            {(["printer_x", "printer_y", "printer_z"] as const).map((k, i) => (
              <div key={k}>
                <Label className="text-xs">{["X", "Y", "Z"][i]} (mm)</Label>
                <Input
                  type="number"
                  className="mt-1"
                  value={params[k]}
                  onChange={(e) => setParams({ [k]: parseFloat(e.target.value) || 0 } as never)}
                />
              </div>
            ))}
          </div>
        </Section>

        {/* CONECTORES */}
        <Section icon={<Cog className="h-4 w-4" />} title="Conectores">
          <SliderRow
            label="Diâmetro"
            unit="mm"
            value={params.connector_diameter}
            min={2} max={20} step={0.5}
            onChange={(v) => setParams({ connector_diameter: v })}
          />
          <SliderRow
            label="Espaçamento mínimo"
            unit="mm"
            value={params.connector_spacing}
            min={5} max={30} step={0.5}
            onChange={(v) => setParams({ connector_spacing: v })}
          />
          <SliderRow
            label="Tolerância do encaixe"
            unit="mm"
            value={params.connector_tolerance}
            min={0.1} max={2.0} step={0.1}
            onChange={(v) => setParams({ connector_tolerance: v })}
            hint="0.3-0.5 = apertado, 0.8+ = folgado"
          />
        </Section>

        {/* AVANÇADO */}
        <Section icon={<Sliders className="h-4 w-4" />} title="Avançado">
          <SliderRow
            label="Escala"
            unit="×"
            value={params.scale_factor}
            min={0.1} max={5} step={0.1}
            onChange={(v) => setParams({ scale_factor: v })}
          />
          <SliderRow
            label="Beam width"
            unit=""
            value={params.beam_width}
            min={1} max={10} step={1}
            onChange={(v) => setParams({ beam_width: Math.round(v) })}
            hint="Maior = qualidade × tempo"
          />
          <label className="flex items-center gap-2 mt-2 cursor-pointer">
            <input
              type="checkbox"
              checked={params.part_separation}
              onChange={(e) => setParams({ part_separation: e.target.checked })}
              className="h-4 w-4 rounded accent-orange-600"
            />
            <span className="text-sm">Separar corpos antes de cortar</span>
          </label>
        </Section>
      </CardContent>
    </Card>
  );
}

function Section({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-orange-600 dark:text-orange-400">
        {icon}
        {title}
      </div>
      <div className="space-y-3">{children}</div>
    </div>
  );
}

function SliderRow({
  label,
  unit,
  value,
  min,
  max,
  step,
  onChange,
  hint,
}: {
  label: string;
  unit: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  hint?: string;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <Label className="text-xs">{label}</Label>
        <div className="font-mono text-sm font-semibold text-orange-600 dark:text-orange-400">
          {value} {unit}
        </div>
      </div>
      <Slider
        className="mt-2"
        value={[value]}
        min={min}
        max={max}
        step={step}
        onValueChange={(v) => onChange(v[0])}
      />
      {hint && <div className="mt-1 text-[10px] text-zinc-500">{hint}</div>}
    </div>
  );
}
