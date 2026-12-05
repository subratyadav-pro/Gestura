
from abc import ABC, abstractmethod
class BaseModule(ABC):
    @abstractmethod
    def initialize(self) -> bool:
        pass
    
    @abstractmethod
    def cleanup(self) -> bool:
        pass