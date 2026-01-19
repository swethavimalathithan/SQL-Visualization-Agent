import { VegaLite } from 'react-vega'
import type { VegaLiteSpec } from '@/types/api'

interface ChartRendererProps {
  spec: VegaLiteSpec
}

export function ChartRenderer({ spec }: ChartRendererProps) {
  // Validate spec has required data
  if (!spec || !spec.data || !spec.data.values || spec.data.values.length === 0) {
    return (
      <div className="border rounded-lg p-4 bg-gray-50 text-gray-500 text-center">
        No data available for visualization
      </div>
    )
  }

  // Ensure proper sizing for responsive charts
  const responsiveSpec = {
    ...spec,
    width: 500,
    height: 300,
    autosize: { type: 'fit', contains: 'padding' },
  }

  return (
    <div className="border rounded-lg p-4 bg-white overflow-x-auto">
      <VegaLite
        spec={responsiveSpec as any}
        actions={{ export: true, source: false, compiled: false, editor: false }}
      />
    </div>
  )
}
