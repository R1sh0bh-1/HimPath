"""Curated Indian winter corridors covering Himalayan passes and dense-fog highways."""

from himpath_core.models import CorridorPreset

CORRIDOR_PRESETS: dict[str, CorridorPreset] = {
    "manali-sissu": CorridorPreset(
        id="manali-sissu",
        name="Manali -> Atal Tunnel -> Sissu",
        region="Himachal Pradesh",
        corridor_type="mountain",
        start_name="Manali Mall Road",
        end_name="Sissu Helipad",
        start_lat=32.2396,
        start_lon=77.1887,
        end_lat=32.4789,
        end_lon=77.1292,
        summary="High-altitude Solang and North Portal black-ice corridor above 3,000m.",
        dead_zone_note="Frequent cellular blackouts between Dhundi, South Portal, and Sissu.",
        fallback_points=[
            (32.2396, 77.1887, 1950.0),
            (32.2750, 77.1820, 2120.0),
            (32.3180, 77.1560, 2480.0),
            (32.3540, 77.1360, 2860.0),
            (32.3710, 77.1450, 3060.0),
            (32.4180, 77.1420, 3070.0),
            (32.4480, 77.1330, 3100.0),
            (32.4789, 77.1292, 3120.0),
        ],
    ),
    "shimla-narkanda": CorridorPreset(
        id="shimla-narkanda",
        name="Shimla -> Kufri -> Narkanda",
        region="Himachal Pradesh",
        corridor_type="mountain",
        start_name="Shimla Victory Tunnel",
        end_name="Narkanda Peak",
        start_lat=31.1048,
        start_lon=77.1734,
        end_lat=31.2580,
        end_lon=77.4603,
        summary="Shaded forest switchbacks prone to afternoon melt and 5 PM black ice.",
        dead_zone_note="Patchy reception along Fagu and Hatu ridge stretches.",
        fallback_points=[
            (31.1048, 77.1734, 2150.0),
            (31.0979, 77.2678, 2510.0),
            (31.0870, 77.3100, 2500.0),
            (31.1350, 77.3650, 2420.0),
            (31.1850, 77.4050, 2550.0),
            (31.2250, 77.4350, 2650.0),
            (31.2580, 77.4603, 2708.0),
        ],
    ),
    "dehradun-dhanaulti": CorridorPreset(
        id="dehradun-dhanaulti",
        name="Dehradun -> Mussoorie -> Dhanaulti",
        region="Uttarakhand",
        corridor_type="mountain",
        start_name="Dehradun Rajpur",
        end_name="Dhanaulti Eco Park",
        start_lat=30.3753,
        start_lon=78.0815,
        end_lat=30.4272,
        end_lon=78.2435,
        summary="Rapid 1,500m climb with freezing ridge mist and shaded oak-forest frost.",
        dead_zone_note="Weak signal past Suwakholi on the Mussoorie-Chamba ridge.",
        fallback_points=[
            (30.3753, 78.0815, 750.0),
            (30.4210, 78.0790, 1450.0),
            (30.4598, 78.0644, 2005.0),
            (30.4510, 78.1250, 2140.0),
            (30.4400, 78.1850, 2210.0),
            (30.4272, 78.2435, 2286.0),
        ],
    ),
    "yamuna-exp": CorridorPreset(
        id="yamuna-exp",
        name="Greater Noida -> Agra (Yamuna Exp)",
        region="Uttar Pradesh",
        corridor_type="highway",
        start_name="Zero Point Greater Noida",
        end_name="Agra Inner Ring Road",
        start_lat=28.4595,
        start_lon=77.5260,
        end_lat=27.2046,
        end_lon=78.0218,
        summary="High-speed expressway where morning radiation fog drops visibility under 100m.",
        dead_zone_note="Low-visibility river crossings near Jewar and Mathura.",
        fallback_points=[
            (28.4595, 77.5260, 202.0),
            (28.2500, 77.5750, 198.0),
            (28.0400, 77.6400, 192.0),
            (27.8200, 77.7200, 185.0),
            (27.6000, 77.8100, 178.0),
            (27.4000, 77.9100, 173.0),
            (27.2046, 78.0218, 171.0),
        ],
    ),
    "nh44-ambala": CorridorPreset(
        id="nh44-ambala",
        name="Delhi -> Karnal -> Ambala (NH-44)",
        region="Haryana / Punjab",
        corridor_type="highway",
        start_name="Singhu Border Delhi",
        end_name="Ambala Cantt",
        start_lat=28.8422,
        start_lon=77.1292,
        end_lat=30.3398,
        end_lon=76.8427,
        summary="Major winter student travel artery hit by dense dawn fog and slow truck convoys.",
        dead_zone_note="Canal crossings near Panipat and Karnal form sudden fog pockets.",
        fallback_points=[
            (28.8422, 77.1292, 215.0),
            (29.1050, 77.0650, 220.0),
            (29.3909, 76.9635, 228.0),
            (29.6857, 76.9905, 245.0),
            (29.9695, 76.8783, 256.0),
            (30.3398, 76.8427, 272.0),
        ],
    ),
}


def list_corridors() -> list[CorridorPreset]:
    return list(CORRIDOR_PRESETS.values())


def get_corridor_preset(corridor_id: str) -> CorridorPreset:
    if corridor_id not in CORRIDOR_PRESETS:
        raise KeyError(f"Unknown corridor_id: {corridor_id}")
    return CORRIDOR_PRESETS[corridor_id]
