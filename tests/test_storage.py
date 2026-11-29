import importlib

from firetran import protocol as P


def test_rename_fire_moves_folder_and_paths(tmp_path, monkeypatch):
    monkeypatch.setenv('FIRETRAN_DATA_DIR', str(tmp_path))
    from firetran import storage
    importlib.reload(storage)
    pr = P.Project(fire_name='Guajares', country='ES', year=2022, fire_start='2022-09-08')
    folder = storage.fire_dir(pr)
    (folder / 'perimeter_x.gpkg').write_text('x')
    pr.perimeter_file = str(folder / 'perimeter_x.gpkg')
    storage.save(pr)
    old = pr.code
    pr.fire_name = 'Los Guájares'
    new = storage.rename_fire(pr, old)
    assert new.name == 'FT-ES-LosGuajares2022'
    assert not (tmp_path / old).exists()
    assert (new / 'perimeter_x.gpkg').exists()
    assert pr.perimeter_file == str(new / 'perimeter_x.gpkg')
    assert storage.load(new / 'project.json').fire_name == 'Los Guájares'
