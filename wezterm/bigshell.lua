-- Big Shell colour scheme and SSH domain for WezTerm. Merge into ~/.wezterm.lua.
local wezterm = require 'wezterm'
local M = {}
function M.apply(config)
  config.color_schemes = config.color_schemes or {}
  config.color_schemes['Big Shell'] = {
    background = '#0B0E0D', foreground = '#A9B8AE',
    cursor_bg = '#C3DCCB', cursor_fg = '#0B0E0D', cursor_border = '#C3DCCB',
    selection_bg = '#2A3A33', selection_fg = '#E8EEE9',
    ansi    = { '#0B0E0D', '#D8342C', '#8FB39A', '#C9A45C', '#3D7FA8', '#B0705A', '#3FB8B8', '#A9B8AE' },
    brights = { '#4A5650', '#FF4A3D', '#C3DCCB', '#E3D35A', '#6FB6DC', '#E8743B', '#7FE6E6', '#E8EEE9' },
  }
  config.ssh_domains = config.ssh_domains or {}
  table.insert(config.ssh_domains, { name = 'bigshell', remote_address = 'bigshell', username = 'raiden', multiplexing = 'None' })
  wezterm.on('update-status', function(window, pane)
    local o = window:get_config_overrides() or {}
    local want = (pane:get_domain_name() == 'bigshell') and 'Big Shell' or nil
    if o.color_scheme ~= want then o.color_scheme = want; window:set_config_overrides(o) end
  end)
  config.keys = config.keys or {}
  table.insert(config.keys, { key = 'b', mods = 'CTRL|SHIFT|ALT', action = wezterm.action.SpawnTab { DomainName = 'bigshell' } })
end
return M
