import csv
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
from pedestrian_counts import average_counts, read_mapping


class AverageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, header, rows):
        path = self.root/name
        with path.open('w', newline='') as f:
            writer = csv.writer(f); writer.writerow(header); writer.writerows(rows)
        return path

    def test_four_counters_missing_and_zero(self):
        counts = self.write('counts.csv', ['Location_ID','Sensing_Date','HourDay','Total_of_Directions'],
            [[str(i),'2025-01-01',0,i*10] for i in range(1,5)] +
            [['1','2025-01-01',1,0],['2','2025-01-01',1,''],['3','2025-01-01',1,30]])
        output = list(average_counts(counts, {'road':['1','2','3','4']}))
        self.assertEqual(len(output),8760)
        self.assertEqual(output[0]['pedestrian_count_mean'],25)
        self.assertTrue(output[0]['complete_coverage'])
        self.assertEqual(output[1]['pedestrian_count_mean'],15)
        self.assertEqual(output[1]['sensors_reporting'],2)
        self.assertFalse(output[1]['complete_coverage'])
        self.assertEqual(output[2]['pedestrian_count_mean'],'')

    def test_duplicates_fail(self):
        counts = self.write('counts.csv',['Location_ID','Sensing_Date','HourDay','Total_of_Directions'],
            [['1','2025-01-01',0,10],['1','2025-01-01',0,20]])
        with self.assertRaisesRegex(ValueError,'Duplicate sensor/date/hour'):
            next(average_counts(counts,{'road':['1']}))

    def test_mapping_parsing_and_selection_mismatch(self):
        selected=self.write('selected.csv',['road_segment_id'],[['123']])
        mapping=self.write('map.csv',['road_segment_id','pedestrian_sensor_id','On_road'],[['123','1, 2,3,4','FALSE']])
        self.assertEqual(read_mapping(mapping,selected),{'123':['1','2','3','4']})
        self.write('selected.csv',['road_segment_id'],[['124']])
        with self.assertRaisesRegex(ValueError,'Road-list mismatch'):read_mapping(mapping,selected)

if __name__ == '__main__':unittest.main()
