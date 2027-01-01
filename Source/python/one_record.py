"""The health log has one record for all versions of Maya. seizure_tracker.py keeps it beside the database; this tells that plugin where the record is.

The plugin itself stays as it is, byte for byte. Tests have a database of their own, and there the plugin decides alone.
"""
import config
import places

def join(module):
    """Right after the plugin is loaded, before anything reads or writes."""
    import activity
    own = module.file
    def file():
        if activity.DB.parent!=config.DATA or places.HEALTH==own():
            return own()
        return places.HEALTH if places.HEALTH.parent.is_dir() else own()
    module.file = file
