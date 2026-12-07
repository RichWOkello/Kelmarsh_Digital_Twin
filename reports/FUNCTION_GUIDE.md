# Interview guide to the reviewed functions

The complete files are included in the repository. Names below match the executable source. Required library names, exact file names and programming identifiers are retained even when they contain shortened words.

## source/model_training.py

| Function | Plain-language explanation |
|---|---|
| `PowerCurve.fit` | Learn the median healthy power for each half-metre-per-second wind-speed interval. |
| `PowerCurve.predict` | Look up expected power in a fitted interval; return missing when the interval was not learned. |
| `metrics` | Calculate prediction error and explained variation only for finite measurement and prediction pairs. |
| `predict_model` | Construct the selected input features and predict complete rows; dispatch sequence models to their window-based prediction method. |
| `make_neural_network` | Create the two hidden layers, fixed seed, training stopping policy and separate input and output scaling. |
| `fit_candidate` | Fit a conventional candidate, preserve warnings and collect the actual neural network iteration count and convergence flag. |
| `conventional_candidates` | Construct the same baseline and nonlinear candidates as before, with and without blade pitch. |
| `add_sequence_candidates` | Fit optional thermal candidates on uninterrupted early healthy windows and retain only candidates with sufficient validation coverage. |
| `rank_candidates` | Find the common validation rows, score every candidate on that intersection and mark the lowest-error candidate as selected. |
| `fit_turbine` | Coordinate the fitting and validation process separately for every measured target. The held-out years never enter this model selection. |
| `residuals` | Subtract expected behaviour from measured behaviour, in the original physical units. |
| `residual_scale` | Learn the median and robust scale of residuals using only the first calibration partition. |
| `scores` | Standardise residuals, combine their magnitudes and smooth causally. Reset the filter at missing or non-operating intervals. |
| `calibrate` | Estimate warning and alarm thresholds on the later calibration partition. Resample daily blocks to describe threshold uncertainty. |
| `alarms` | Count consecutive threshold exceedances and identify the first interval of each persistent alarm. |
| `fleet_reference` | Compare each turbine with the median of at least three other generating turbines, excluding itself. |

## source/sequence_model.py

| Function | Plain-language explanation |
|---|---|
| `window_rows` | Form consecutive windows of environmental and control inputs. Each prediction corresponds to the final timestamp of its window. Reject gaps, missing features and, when specified, non-healthy windows. |
| `torch_library` | Import the optional PyTorch dependency only when needed, with a clear installation error when unavailable. |
| `make_network` | Construct a small long short-term memory layer and one temperature output. The internal `forward` method uses the final hidden response. |
| `TemperatureSequenceModel.__init__` | Store window length, training limit, blade-pitch option and seed. |
| `TemperatureSequenceModel.fit_frame` | Fit the scalers using healthy training windows, update the network weights on batches, and record whether its training-loss patience policy was met. Store the best weights as numerical arrays. |
| `TemperatureSequenceModel.predict_frame` | Build eligible windows, reconstruct the fitted network, predict in batches and reverse the target scaling. Missing windows remain missing. |

The default window contains twelve measurements (the current observation and eleven prior observations). The model has twenty-four recurrent units. Training uses a maximum of forty epochs and five epochs of patience. These are provisional design choices, not empirically tuned results. The optional network training path has not been executed. The conventional candidates are compared on the same common validation rows whenever a recurrent candidate is included. The candidate with lowest measured error wins; there is no preference for complexity. Reaching a stopping criterion is not proof of optimal weights.

## digital_twin/scene.js

| Function | Plain-language explanation |
|---|---|
| `finite` | Check that a measurement is a genuine finite number before using it in the scene. |
| `createScene` | Initialise the three-dimensional world, camera, lighting, renderer, user controls, geometry, wind ribbons and animation loop. |
| `reset` | Restore the original view of the farm. |
| `addGround` | Build a mesh using validated terrain elevations or the explicitly labelled flat ground. |
| `mesh` | Construct and place a visible object and configure its shadows. |
| `bladeGeometry` | Construct a tapered and twisted illustrative blade surface from cross sections. |
| `label` | Create a readable turbine identifier as a billboard facing the viewer. |
| `buildTurbine` | Build one tower, nacelle, rotor, blade pivots, health markers and illustrative wake at the reviewed position and hub height. |
| `applyTurbineMeasurements` | Apply measured rotor speed, blade pitch, nacelle bearing and health state; hide unavailable geometry rather than invent readings. |
| `setRows` | Update all turbines and combine available wind-direction vectors to drive the decorative farm-wide flow ribbons. |
| Pointer handlers | Distinguish a click from camera dragging, cast a ray through the camera and select the intersected turbine. |
| `select` | Highlight the selected turbine identifier. |
| `resize` | Keep the camera aspect ratio and renderer size consistent with the viewport. |
| `animate` | Advance rotor rotation and wind ribbons using elapsed browser time, then update the controls and render the next frame. |

## digital_twin/main.js

| Function | Plain-language explanation |
|---|---|
| `$`, `finite`, `fmt`, `unit`, `time` | Locate page elements, recognise available numeric values, format measurements, identify units and convert the replay position into a timestamp. |
| `api` | Request application data and surface server errors. |
| `element`, `message`, `report` | Create safe text elements and display status and errors. |
| `select` | Change the selected turbine, update the view and request its historical measurements. |
| `renderDetail` | Clear old details, locate the selected measurement and call the specialised display functions. |
| `renderSignals` | Display physical measurements and their expected values and residuals. |
| `renderExplanation` | Rank individual contributions and describe the direction of deviations. |
| `renderPeers` | Display the comparison with neighbouring turbines. |
| `updateRows` | Send the selected interval to the scene and update farm totals and monitoring indicators. Unavailable alarms are not shown as zero. |
| `loadFrame` | Request the exact selected time and discard outdated responses after a newer request. |
| `jump` | Convert a selected date to the nearest valid replay interval and refresh relevant panels. |
| Playback handlers | Update the slider, play or pause, change replay speed and request the selected interval. |
| `refreshHistory` | Fetch the preceding signal history and plot measured, expected and residual values. |
| `showPowerSurface` | Request and display the selected turbine's estimated healthy power surface and the actual selected observation. |
| `refreshEvents` | Fetch nearby recorded events and create clickable event rows. |
| `drawTrack`, `drawGlobal` | Draw event markers for the local window and full historical period. |
| Event track handlers | Jump to the recorded event nearest the clicked position. |
| `modeSwitch` | Switch between history and uploaded measurements, reset playback and avoid showing an old frame as a new upload. |
| `analyseUpload` | Submit the uploaded measurement file and display preliminary observations. |
| `showEvaluation` | Display the actual evaluation tables when present; otherwise explicitly report not yet measured. |
| `init` | Check whether a reviewed release exists, load its actual geometry and initialise the scene. |

The readability changes preserve the previous geometry parameters, animation equations, data endpoints and scoring logic. The intentional display change is the missing-result state. JavaScript syntax was checked, but browser behavioural equivalence has not been verified.

## Other review tools

`compare_evaluations.run` creates two separate releases using the same configuration and different test-period source files. `compare_tables` performs an outer join on unique record keys so that missing records do not disappear from the comparison. `prepare_terrain.reviewed_geometry` obtains positions from the verified static source; `bounds` determines the tile selection rectangle; `mosaic` builds a georeferenced raster and checks the six elevations. `verify_downloads.main` checks local source bytes against the published manifest rather than inventing checksums.
