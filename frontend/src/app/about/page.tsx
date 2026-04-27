import { Sparkles, Cpu, Zap, Box } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-8 md:px-8 md:py-12 space-y-6">
      <div className="text-center space-y-3">
        <Badge variant="default" className="gap-1">
          <Sparkles className="h-3 w-3" />
          v1.0
        </Badge>
        <h1 className="text-4xl md:text-5xl font-bold gradient-text">SparkLab</h1>
        <p className="text-lg text-zinc-600 dark:text-zinc-400 max-w-2xl mx-auto">
          Particionamento de modelos 3D em peças imprimíveis com IA Gemini integrada.
        </p>
      </div>

      <div className="grid md:grid-cols-3 gap-4">
        <FeatureCard
          icon={<Zap className="h-6 w-6" />}
          title="Beam Search"
          desc="Algoritmo de busca por planos de corte ótimos baseado no paper Matusik Chopper (MIT)."
        />
        <FeatureCard
          icon={<Box className="h-6 w-6" />}
          title="Auto-conectores"
          desc="Simulated annealing posiciona pinos de encaixe automaticamente nas faces de corte."
        />
        <FeatureCard
          icon={<Cpu className="h-6 w-6" />}
          title="IA Gemini"
          desc="Assistente que ajusta os parâmetros via function calling com base no que você descreve."
        />
      </div>

      <Card>
        <CardContent className="p-6 prose prose-sm dark:prose-invert max-w-none">
          <h2>Como funciona</h2>
          <ol>
            <li><b>Análise da malha</b> — vértices, faces, dimensões, watertight check</li>
            <li><b>Beam search</b> — explora árvores BSP candidatas avaliando ajuste do volume da impressora</li>
            <li><b>Posicionamento de conectores</b> — simulated annealing minimiza colisões e maximiza estabilidade</li>
            <li><b>Boolean operations</b> — adiciona pinos / subtrai slots em cada peça via manifold3d</li>
            <li><b>Exportação</b> — STLs prontos pra importar no slicer</li>
          </ol>

          <h2>Parâmetros</h2>
          <table>
            <thead><tr><th>Parâmetro</th><th>Descrição</th></tr></thead>
            <tbody>
              <tr><td><code>beam_width</code></td><td>Quantas árvores BSP candidatas por iteração. Maior = melhor, mais lento</td></tr>
              <tr><td><code>connector_diameter</code></td><td>Lado dos pinos cúbicos (mm)</td></tr>
              <tr><td><code>connector_spacing</code></td><td>Distância mínima entre conectores adjacentes</td></tr>
              <tr><td><code>connector_tolerance</code></td><td>Folga extra nos slots. 0.3-0.5 = apertado, 0.8+ = folgado</td></tr>
              <tr><td><code>scale_factor</code></td><td>Multiplicador antes do corte</td></tr>
              <tr><td><code>part_separation</code></td><td>Pré-separa corpos desconectados</td></tr>
            </tbody>
          </table>

          <h2>Stack</h2>
          <ul>
            <li><b>Backend:</b> FastAPI + pychop3d + trimesh + manifold3d (Python 3.13)</li>
            <li><b>Frontend:</b> Next.js 16 + React 19 + Tailwind v4 + shadcn-style components</li>
            <li><b>3D:</b> Three.js + react-three-fiber + drei</li>
            <li><b>IA:</b> google-genai SDK + Gemini 2.5 Flash com function calling</li>
            <li><b>State:</b> Zustand</li>
            <li><b>Notifications:</b> Sonner</li>
          </ul>

          <h2>Créditos</h2>
          <p>
            Baseado no paper <a href="https://groups.csail.mit.edu/manip/pubs/Chopper_SIGGRAPH_2012.pdf" target="_blank" rel="noopener">Chopper: Partitioning Models into 3D-Printable Parts</a> de Luo, Baran, Rusinkiewicz e Matusik (MIT, SIGGRAPH 2012). Implementação Python via <a href="https://github.com/gregstarr/pychop3d" target="_blank" rel="noopener">pychop3d</a> de Greg Starr.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

function FeatureCard({ icon, title, desc }: { icon: React.ReactNode; title: string; desc: string }) {
  return (
    <Card className="group hover:-translate-y-1 hover:shadow-xl hover:shadow-orange-500/10 transition-all">
      <CardContent className="p-5">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl gradient-bg text-white mb-3 shadow-lg shadow-orange-500/30">
          {icon}
        </div>
        <div className="font-semibold mb-1">{title}</div>
        <p className="text-sm text-zinc-500">{desc}</p>
      </CardContent>
    </Card>
  );
}
