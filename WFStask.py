import os

from qgis.PyQt.QtCore import pyqtSignal
from qgis.core import QgsTask, QgsMessageLog, Qgis

from .WFSdownloader import WFSDownloader
from .PluginUtils import get_string_from_yaml


class TASK_process_wfs_layer(QgsTask):
    """Task to process WFS layers."""
    progressChanged = pyqtSignal(int)
    taskCanceled = pyqtSignal(bool)
    taskError = pyqtSignal(str)
    taskFinished = pyqtSignal(list)

    def __init__(self, wfs_layers, ymin, xmin, ymax, xmax, current_extent, polygon, flag, label, progress_bar,
                 run_button, abort_button, polygon_button, extent_button, LandUseLayers,
                 config_path=None):

        super().__init__("Process WFS Layers", QgsTask.CanCancel)
        self.wfs_layers = wfs_layers
        self.ymin, self.xmin, self.ymax, self.xmax = ymin, xmin, ymax, xmax
        self.current_extent, self.polygon, self.AreaFlag = current_extent, polygon, flag
        self.label, self.progressBar = label, progress_bar
        self.runButton, self.abortButton = run_button, abort_button
        self.polygonButton, self.extentButton = polygon_button, extent_button
        self._is_canceled, self.plus_one_index, self.layer = False, 0, None
        self.LandUseLayers = LandUseLayers
        if self.abortButton is not None:
            self.abortButton.clicked.connect(self.cancel)
        if config_path is not None:
            self.config_path = config_path
        else:
            self.config_path = os.path.join(os.path.dirname(__file__), 'config')

    def _update_progress_bar(self):
        """Update the progress bar based on the number of WFS layers in config."""
        percentage = int(round(100 / len(self.wfs_layers)))
        increment = percentage + (1 if self.plus_one_index % 2 else 0) - 1
        if self.progressBar is not None:
            new_value = min(self.progressBar.value() + increment, 99)
            self.progressChanged.emit(new_value)
        self.plus_one_index += 1

    def finished(self, result):
        """Handle the completion of the task."""
        QgsMessageLog.logMessage("Task of processing layers completed.", "CzLandUseCN", level=Qgis.Info,
                                 notifyUser=False)
        self.taskFinished.emit(self.LandUseLayers)

    def run(self):
        """Run the task to process WFS layers."""
        QgsMessageLog.logMessage("Download task started.", "CzLandUseCN",
                                 level=Qgis.Info, notifyUser=False)

        wfs_downloader = WFSDownloader(os.path.join(os.path.dirname(__file__), 'config', 'layers_merging_order.csv'),
                                       self.AreaFlag, self.polygon, False)

        self._update_progress_bar()
        LPISconfigpath = os.path.join(self.config_path, 'LPIS.yaml')
        LPISURI = get_string_from_yaml(LPISconfigpath, "URI")
        LPISlayername = get_string_from_yaml(LPISconfigpath, "layer_name")
        self.LandUseLayers = wfs_downloader.GetLPISLayer(LPISURI, LPISlayername, LPISconfigpath, self.ymin, self.xmin,
                                                         self.ymax, self.xmax, self.current_extent, self.LandUseLayers)

        try:
            zabaged_URL = get_string_from_yaml(os.path.join(self.config_path, 'ZABAGED.yaml'),
                                               "URI")

            i = 1
            for self.layer in self.wfs_layers:
                if self._is_canceled:
                    return False
                if i > 1:
                    self._update_progress_bar()
                i += 1

                wfsLayer = wfs_downloader.process_wfs_layer(self.layer, self.ymin, self.xmin, self.ymax, self.xmax,
                                                            self.current_extent, zabaged_URL)
                if wfsLayer is None or wfsLayer.featureCount() == 0:
                    continue
                if self.AreaFlag and self.polygon:
                    clippedLayer = wfs_downloader.ClipByPolygon(wfsLayer)
                    if clippedLayer is None:
                        # no features of this layer within the polygon
                        QgsMessageLog.logMessage(f"No features of {self.layer} within polygon, skipping.",
                                                 "CzLandUseCN", level=Qgis.Info, notifyUser=False)
                        continue
                    self.LandUseLayers.append(clippedLayer)
                else:
                    self.LandUseLayers.append(wfsLayer)
            return True
        except Exception as e:
            QgsMessageLog.logMessage(f"Error occurred: {e}", "CzLandUseCN", level=Qgis.Warning,
                                     notifyUser=True)
            self.taskError.emit(str(e))
            return False

    def cancel(self):
        """Cancel the task."""
        super().cancel()
        self._is_canceled = True
        self.taskCanceled.emit(True)
