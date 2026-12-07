"""Configuration management for Gestura plugins and modes."""

from pathlib import Path

import yaml
from app.mode import GesturaMode
from plugins.plugin_discovery import UniqueKeySafeLoader
import re


class PluginConfig:
    def __init__(self, config_path: str | Path) -> None:
        self._config: dict | None = None
        if not isinstance(config_path, (str, Path)):
            raise TypeError(f"{config_path} should be string or path ")
        if isinstance(config_path, str):
            if not config_path.strip():
                raise ValueError(f"{config_path} should not be empty")
        config_path = Path(config_path)
        config_path = config_path.resolve()
        if not  config_path.exists():
            raise FileNotFoundError(f"{config_path} file is not found ")
        if config_path.is_dir():
            raise IsADirectoryError(f"{config_path} is a directory")
        if not config_path.is_file():
            raise ValueError(f"{config_path} is not a file type")
        if  config_path.suffix.lower() not in (".yaml", ".yml"):
            raise ValueError(f"{config_path} is not a yaml or yml file") 
        self._config_path = config_path
        
    def read_config(self) -> dict:
        try:
            with self._config_path.open("r", encoding="utf-8") as file:
                data = yaml.load(file, Loader=UniqueKeySafeLoader)
        except yaml.YAMLError as e :
            raise ValueError(f"Invalid YAML configuration in {self._config_path}: {e}") from e
        if data is None:
            raise ValueError(f"{data} cannot be None type")
        if not isinstance(data, dict):
            raise ValueError(f"{data} should be dictionary")
        return data 

    def validate_config(self, data : dict) -> None:
        if not isinstance(data , dict):
            raise TypeError(f"{data} should be dictionary ")
        required_keys = {"schema_version", "plugins", "modes"}
        for key in data:
            if not isinstance(key, str):
                raise TypeError(f"{key} should be string ")
        actual_keys = set(data.keys())
        missing_keys = required_keys - actual_keys
        if missing_keys:
            raise ValueError(f"{missing_keys} are missing ")
        unknown_keys = actual_keys - required_keys
        if unknown_keys:
            raise ValueError(f"{unknown_keys} are unknown ")
        schema_version = data["schema_version"]
        if type(schema_version) is not int :
            raise TypeError(f"{schema_version} should be an Integer ")
        if schema_version != 1:
            raise ValueError(f"{schema_version} should be equal to one ")
        self._validate_plugins(data["plugins"])
        self._validate_modes(data["modes"])
    

    def _validate_plugins(self, plugins: dict) -> None:
        if not isinstance(plugins, dict):
            raise TypeError(f"{plugins} should be a dictionary")

        for plugin_id, setting in plugins.items():

            if not isinstance(plugin_id, str):
                raise TypeError(f"{plugin_id} should be string")

            if re.fullmatch("[a-z][a-z0-9_.-]*", plugin_id) is None:
                raise ValueError(f"{plugin_id} is not supported format")

            if not isinstance(setting, dict):
                raise TypeError(f"{setting} should be dictionary")

            for key in setting:
                if not isinstance(key, str):
                    raise TypeError(f"{key} should be string")

            required_keys = {"enabled"}
            actual_keys = set(setting.keys())

            missing_keys = required_keys - actual_keys
            unknown_keys = actual_keys - required_keys

            if missing_keys:
                raise ValueError(f"{missing_keys} are missing")

            if unknown_keys:
                raise ValueError(f"{unknown_keys} are unknown")

            enabled = setting["enabled"]

            if type(enabled) is not bool:
                raise TypeError(f"{enabled} should be bool type")

    def _validate_modes(self, modes: dict) -> None:
        if not isinstance(modes , dict):
            raise TypeError(f"{modes} should be a dictonary ")
        for mode_name, setting in modes.items():
            if not isinstance(mode_name, str):
                raise TypeError(f"{mode_name} should be string ")
            if mode_name not in GesturaMode.__members__:
                raise ValueError(f"{mode_name} is not a GesturaMode members ")
            if not isinstance(setting, dict):
                raise TypeError(f"{setting} should be Dictionary ")
            for key in setting.keys():
                if not isinstance(key, str):
                    raise TypeError(f"{key} should be string ")
            required_keys = {"enabled" , "plugins"}
            actual_keys = set(setting.keys())
            missing_keys = required_keys - actual_keys
            unknown_keys = actual_keys - required_keys

            if missing_keys:
                raise ValueError(f"{missing_keys} are missing")
            if unknown_keys:
                raise ValueError(f"{unknown_keys} are unknown")
            enabled = setting["enabled"]
            plugin_ids = setting["plugins"]

            if type(enabled) is not bool:
                raise TypeError(f"{enabled} should be bool type")

            if not isinstance(plugin_ids, list):
                raise TypeError("Plugins should be a list")

            seen: set[str] = set()

            for plugin_id in plugin_ids:

                if not isinstance(plugin_id, str):
                    raise TypeError(f"{plugin_id} should be string")

                if re.fullmatch("[a-z][a-z0-9_.-]*", plugin_id) is None:
                    raise ValueError(f"Invalid plugin ID: {plugin_id}")

                if plugin_id in seen:
                    raise ValueError(f"Duplicate plugin ID: {plugin_id}")

                seen.add(plugin_id)

            if enabled and not plugin_ids:
                raise ValueError(
                    f"Enabled mode {mode_name} cannot have an empty plugin list"
                )
           
            
    def load(self) -> None:
        data  = self.read_config()
        self.validate_config(data)
        self._config = data

    def is_loaded(self) ->bool:
        if self._config is not None:
            return True
        return False
    
    def get_schema_version(self) -> int:
        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")
        return self._config['schema_version']
    
    def is_plugin_enabled(self, plugin_id: str) -> bool:
        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")

        if not isinstance(plugin_id, str):
            raise TypeError(f"{plugin_id} should be string")

        if re.fullmatch("[a-z][a-z0-9_.-]*", plugin_id) is None:
            raise ValueError(f"Invalid plugin ID: {plugin_id}")

        plugins = self._config["plugins"]

        if plugin_id not in plugins:
            return False

        return plugins[plugin_id]["enabled"]
    
    def get_enabled_plugins(self) -> tuple[str, ...]:
        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")

        enabled_plugins: list[str] = []

        for plugin_id, setting in self._config["plugins"].items():
            if setting["enabled"]:
                enabled_plugins.append(plugin_id)

        return tuple(enabled_plugins)
    def is_mode_enabled(self, mode: GesturaMode) -> bool:
        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")

        if not isinstance(mode, GesturaMode):
            raise TypeError(f"{mode} should be a GesturaMode instance")

        modes = self._config["modes"]
        mode_name = mode.name

        if mode_name not in modes:
            return False

        return modes[mode_name]["enabled"]
    def get_required_plugins(self, mode: GesturaMode) -> tuple[str, ...]:

        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")

        if not isinstance(mode, GesturaMode):
            raise TypeError(f"{mode} should be a GesturaMode instance")

        modes = self._config["modes"]
        mode_name = mode.name

        if mode_name not in modes:
            raise ValueError(f"{mode_name} is not configured")

        if not modes[mode_name]["enabled"]:
            raise ValueError(f"{mode_name} is disabled")

        return tuple(modes[mode_name]["plugins"])
    def get_enabled_modes(self) -> tuple[GesturaMode, ...]:
        if not self.is_loaded():
            raise RuntimeError("Plugin configuration has not been loaded")

        enabled_modes: list[GesturaMode] = []

        for mode_name, setting in self._config["modes"].items():
            if setting["enabled"]:
                enabled_modes.append(GesturaMode[mode_name])

        return tuple(enabled_modes)
    