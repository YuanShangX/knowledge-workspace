import { useId } from 'react'
import * as Dropdown from '@radix-ui/react-dropdown-menu'
import { Check, ChevronDown, Monitor, Moon, Sun, Waves, type LucideIcon } from 'lucide-react'
import { useTheme, type ThemeMode } from '@/stores/theme'
import { Menu } from './Menu'
import '@/styles/appearance.css'

const themes = {
  light: { label: '浅色', icon: Sun },
  dark: { label: '深色', icon: Moon },
  lake: { label: '湖绿', icon: Waves },
  system: { label: '跟随系统', icon: Monitor },
} satisfies Record<ThemeMode, { label: string; icon: LucideIcon }>
const modes = Object.keys(themes) as ThemeMode[]

export function ThemeMenu({ login = false }: { login?: boolean }) {
  const { mode, setMode } = useTheme()
  const { icon: Icon, label } = themes[mode]
  return (
    <Menu
      align={login ? 'end' : 'start'}
      trigger={
        <button
          type="button"
          className={login ? 'theme-trigger login-theme' : 'theme-trigger nav-theme'}
          title="切换主题"
          aria-label={`切换主题，当前为${label}`}
        >
          <Icon size={login ? 16 : 18} />
          {!login && <span>主题</span>}
          <span className="theme-value">{label}</span>
          <ChevronDown className="theme-chevron" size={14} />
        </button>
      }
    >
      <Dropdown.Label className="theme-heading">外观主题</Dropdown.Label>
      <Dropdown.RadioGroup value={mode} aria-label="外观主题">
        {modes.map((value) => {
          const { label, icon: Option } = themes[value]
          return (
            <Dropdown.RadioItem
              key={value}
              className="menu-item theme-item"
              value={value}
              onSelect={() => setMode(value)}
            >
              <Option size={16} />
              {label}
              <Dropdown.ItemIndicator>
                <Check size={16} />
              </Dropdown.ItemIndicator>
            </Dropdown.RadioItem>
          )
        })}
      </Dropdown.RadioGroup>
    </Menu>
  )
}

function Preview({ mode }: { mode: ThemeMode }) {
  return (
    <span className="theme-preview" aria-hidden="true">
      <span className="theme-sample" data-swatch={mode} />
      {mode === 'system' && <span className="theme-sample" data-swatch="dark" />}
    </span>
  )
}

export function ThemeOptions({ compact = false }: { compact?: boolean }) {
  const { mode, setMode } = useTheme()
  const name = useId()
  return (
    <fieldset className={compact ? 'theme-options mini' : 'theme-options'} aria-label="外观主题">
      {modes.map((value) => {
        const { label, icon: Icon } = themes[value]
        return (
          <label className="theme-option" key={value}>
            <input
              type="radio"
              name={name}
              value={value}
              checked={mode === value}
              onChange={() => setMode(value)}
            />
            {!compact && <Preview mode={value} />}
            <span className="theme-caption">
              <Icon size={16} />
              {label}
              {!compact && mode === value && <Check size={15} />}
            </span>
          </label>
        )
      })}
    </fieldset>
  )
}
