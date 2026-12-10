import { useState } from 'react'
import { filtrarRegioes } from '../data/regioes'

interface RegionPickerProps {
  value: string
  onChange: (region: string) => void
  label?: string
}

/** Busca entre as Regiões Administrativas do DF e os bairros do Plano Piloto. */
export function RegionPicker({ value, onChange, label = 'Buscar região do DF' }: RegionPickerProps) {
  const [termo, setTermo] = useState('')
  const opcoes = filtrarRegioes(termo)

  return (
    <div className="region-picker">
      <input
        type="search"
        aria-label={label}
        placeholder="Buscar região (ex.: Ceilândia, Taguatinga)"
        value={termo}
        onChange={(e) => setTermo(e.target.value)}
      />
      <div className="settings-chips region-picker-list" role="listbox" aria-label="Regiões do DF">
        {opcoes.map((reg) => (
          <button
            type="button"
            role="option"
            aria-selected={value === reg}
            key={reg}
            className={value === reg ? 'active' : ''}
            onClick={() => onChange(reg)}
          >
            {reg}
          </button>
        ))}
        {opcoes.length === 0 && <small>Nenhuma região do DF com esse nome.</small>}
      </div>
    </div>
  )
}
