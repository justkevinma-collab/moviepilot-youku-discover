# MoviePilot Youku Discover

MoviePilot plugin that adds Youku data browsing support to the Discover page.

Plugin metadata:

- Name: 优酷探索
- Class: `YouKuDiscover`
- Version: `1.0.0`
- Original author field: `DDSRem`

## Install

Copy the `youkudiscover` directory into your MoviePilot plugin directory, then restart MoviePilot or reload plugins.

Example target layout:

```text
plugins/
  youkudiscover/
    __init__.py
```

Enable the plugin from the MoviePilot plugin page.

## Notes

- The plugin uses MoviePilot runtime settings such as `settings.API_TOKEN`; no token is hardcoded here.
- No personal account, cookie, host, token, or password value is included in this repository.

## AI Notice

This public release package and documentation were organized with AI assistance on 2026-07-08. Review the code before production use.
