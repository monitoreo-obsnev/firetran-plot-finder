from firetran import protocol as p


def test_plot_code():
    fire = p.fire_code('es', 'Los Guájares', 2022)
    assert fire == 'FT-ES-LosGuajares2022'
    assert p.plot_code(fire, 3, True, 1) == 'FT-ES-LosGuajares2022-H03-IN-01'
    assert p.plot_code(fire, 12, False, 7) == 'FT-ES-LosGuajares2022-H12-OUT-07'


def test_fire_code_keeps_year_once():
    assert p.fire_code('GR', 'Evia 2021', 2021) == 'FT-GR-Evia2021'


def test_snap_to_s2_centre():
    assert p.snap_to_s2_centre(447123.4, 4084567.8) == (447125.0, 4084565.0)
    assert p.snap_to_s2_centre(447120.0, 4084560.0) == (447125.0, 4084565.0)
    assert p.snap_to_s2_centre(447129.99, 4084569.99) == (447125.0, 4084565.0)


def test_severity_class():
    assert p.severity_class(0.05) == 'unburned'
    assert p.severity_class(0.15) == 'low'
    assert p.severity_class(0.30) == 'moderate'
    assert p.severity_class(0.355) == 'high'


def test_project_roundtrip():
    pr = p.Project(fire_name='Los Guájares', country='ES', year=2022)
    d = pr.to_dict()
    d['unknown_field'] = 1
    assert p.Project.from_dict(d).code == 'FT-ES-LosGuajares2022'
