from script.analisis_dampak_bandara import validate_and_prepare_ash_input


def main() -> None:
    # 1. Uji poligon normal + koordinat sumber eksplisit
    valid_plume = {
        "type": "Polygon",
        "coordinates": [[
            [112.922, -8.108],
            [113.250, -7.850],
            [113.380, -7.950],
            [113.050, -8.220],
            [112.922, -8.108],
        ]],
    }
    geom1, src1 = validate_and_prepare_ash_input(valid_plume, [112.922, -8.108])
    print("[TEST 1 - Normal] Valid:", geom1.is_valid, "| Tipe:", geom1.geom_type, "| Sumber:", src1)

    # 2. Uji poligon menyilang sendiri (bow-tie) tanpa koordinat sumber -> fallback ke centroid
    self_intersect_plume = {
        "type": "Polygon",
        "coordinates": [[
            [112.90, -8.10],
            [113.10, -7.90],
            [112.90, -7.90],
            [113.10, -8.10],
            [112.90, -8.10],
        ]],
    }
    geom2, src2 = validate_and_prepare_ash_input(self_intersect_plume, None)
    print("[TEST 2 - Make Valid] Valid:", geom2.is_valid, "| Tipe:", geom2.geom_type, "| Sumber (centroid):", src2)

    # 3. Uji input kosong / salah format -> harus memunculkan ValueError
    for bad_input in [None, {}, {"type": "Point", "coordinates": [112.9, -8.1]}]:
        try:
            validate_and_prepare_ash_input(bad_input, None)
            print("[TEST 3 - Gagal] Seharusnya error untuk:", bad_input)
        except ValueError as exc:
            print("[TEST 3 - OK] Tertangkap ValueError:", exc)


if __name__ == "__main__":
    main()