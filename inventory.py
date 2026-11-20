#!/usr/bin/env python3
"""Project-owned UI inventory: one `kind|name|locator` line per control."""
if __name__ == "__main__":
    print('cli|demo|--scripted')
    print('cli|inventory|inventory.py')
    print('cli|play|play.py')
    print('control|lane-left|a / left arrow')
    print('control|lane-right|d / right arrow')
    print('control|jump|space')
    print('control|restart|r')
    print('handler|lane|neon_dash.sim:NeonDashSim._steer')
    print('handler|jump|neon_dash.sim:NeonDashSim._jump')
    print('handler|restart|neon_dash.sim:NeonDashSim.reset')
