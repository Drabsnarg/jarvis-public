import unittest
from engine_support import temp_home
from jarvis_engine import automations,notifications
from jarvis_gui.runtime import RuntimeView

class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.view=RuntimeView(self.home,self.base,self.volumes)
    def tearDown(self):self.view.close();self.fx.__exit__(None,None,None)
    def test_starters_disabled_dry_run_safe_and_trigger_suggestion_deduplicated(self):
        with self.view._store().connect() as c:
            data=automations.list_recipes(c);self.assertEqual(len(data["recipes"]),9);self.assertFalse(any(x["enabled"] for x in data["recipes"]))
            recipe=next(x for x in data["recipes"] if x["trigger"]=="overdue_task")
            dry=automations.dry_run(c,recipe["id"],"Disposable fixture");self.assertEqual(dry["mutations"],[])
            self.assertEqual(c.execute("SELECT count(*) FROM notification").fetchone()[0],0)
            with self.assertRaises(ValueError):automations.add(c,"Unsafe","overdue_task","shell")
            automations.set_enabled(c,recipe["id"],True)
            first=automations.suggest(c,"overdue_task","task-fixture","A fixture task is overdue.")
            again=automations.suggest(c,"overdue_task","task-fixture","A fixture task is overdue.")
            self.assertEqual(len(first),1);self.assertEqual(again,[])
            self.assertEqual(c.execute("SELECT count(*) FROM notification WHERE category='automation'").fetchone()[0],1)
    def test_runtime_route_validates_and_persists_recipe_controls(self):
        data=self.view.automation_action();self.assertEqual(len(data["recipes"]),9)
        rid=next(x["id"] for x in data["recipes"] if x["trigger"]=="connector_failed")
        result=self.view.automation_action({"action":"dry_run","id":rid,"fixture":"fixture connector failure"})
        self.assertEqual(result["result"]["state"],"dry_run")
        self.assertEqual(self.view.automation_action()["recipes"][5]["enabled"],False)
    
if __name__=="__main__":unittest.main()
