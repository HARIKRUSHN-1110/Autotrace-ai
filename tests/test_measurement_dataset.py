# this is dummy datset that called from sample csv file for assering on the first day, can be deleted later

from autointelligence.measurement.dataset import MeasurementDataset


DATASET_PATH = "data/sample/aeb_measurement.csv"


def test_dataset_loads():
    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert len(dataset.timestamps) == 10
    assert len(dataset.signal_names) == 4


def test_signal_names():
    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert "vehicle_speed" in dataset.signal_names
    assert "relative_distance" in dataset.signal_names
    assert "ttc" in dataset.signal_names
    assert "aeb_state" in dataset.signal_names


def test_get_signal():
    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    ttc = dataset.get_signal("ttc")

    assert ttc.name == "ttc"
    assert ttc.values[0] == 3.20


def test_duration():
    dataset = MeasurementDataset.from_csv(DATASET_PATH)

    assert dataset.duration == 0.09