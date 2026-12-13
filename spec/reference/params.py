#!/usr/bin/env python3
"""Reference model of the AG Controller 1.0.2 parameter layer (Python 3, stdlib only).

Covers: parameter master table, stored-int <-> CSV conversion, every Expression class
(value / setValue / initial / minimum / maximum / step / scaling for the four ExpressionTypes),
the EQ "limit" normalisation (normalizeEQFrequency / Q / Gain / ParametersFromFilterType),
and the RascalModelBridge.setValue write semantics for EQ band parameters.

See parts/parameter-model.md and parts/presets-and-scenes.md for the prose spec.
Run reference/test_params.py to replay the ground-truth vectors captured from the original binary.
"""
import json, math, os, struct, zlib

NUMBER, BOOL, STRING, INDEX = 0, 1, 2, 3      # YQParameterAccessor.ExpressionType

# ----------------------------------------------------------------------------------------------
# Master table. One row per ParameterID (== EnRascalID == CSV column index).
# (id, qml_name, csv_key, expression, scale, min, max, initial, step, scaling)
# min/max/initial/step are the raw Attribution fields in "bridge value" units
# (bridge value = stored int / scale); for PEQFrequency/PEQQ/COMPRatio they are table indices.
# ----------------------------------------------------------------------------------------------
PARAMS = (
    (0, 'PARAM_DUMMY', None, 'Dummy', 1, 0, 0, 0, 0, 1),
    (1, 'PARAM_CH1_fxSend', 'FXSend1', 'Level', 1000, -141, 0, 0, 1, 1),
    (2, 'PARAM_CH1_pan', 'Pan1', 'Pan', 1000, -63, 63, 0, 1, 1),
    (3, 'PARAM_CH1_EQ_hpfOn', 'HPF1.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (4, 'PARAM_CH1_EQBAND5_frequency', 'HPF1.Frequency', 'PEQFrequency', 1, 0, 59, 0, 1, 1000),
    (5, 'PARAM_CH1_COMP_on', 'Comp1.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (6, 'PARAM_CH1_COMP_threshold', 'Comp1.Threshold', 'COMPThreshold', 1000, -60, 0, 0, 1, 1),
    (7, 'PARAM_CH1_COMP_ratio', 'Comp1.Ratio', 'COMPRatio', 1, 0, 14, 0, 1, 1),
    (8, 'PARAM_CH1_COMP_gain', 'Comp1.Gain', 'PEQGain', 100, 0, 180, 20, 1, 10),
    (9, 'PARAM_CH1_COMP_attack', 'Comp1.Attack', 'COMPAttack', 1000, 1, 100, 0, 1, 1),
    (10, 'PARAM_CH1_COMP_release', 'Comp1.Release', 'COMPRelease', 1000, 0, 10000, 0, 1, 1),
    (11, 'PARAM_CH1_EQ_on', 'EQ1.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (12, 'PARAM_CH1_EQBAND1_type', 'EQ1.Low.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (13, 'PARAM_CH1_EQBAND1_frequency', 'EQ1.Low.Freq', 'PEQFrequency', 1, 0, 120, 0, 1, 1000),
    (14, 'PARAM_CH1_EQBAND1_gain', 'EQ1.Low.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (15, 'PARAM_CH1_EQBAND1_q', 'EQ1.Low.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (16, 'PARAM_CH1_EQBAND2_type', 'EQ1.MidLow.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (17, 'PARAM_CH1_EQBAND2_frequency', 'EQ1.MidLow.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (18, 'PARAM_CH1_EQBAND2_gain', 'EQ1.MidLow.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (19, 'PARAM_CH1_EQBAND2_q', 'EQ1.MidLow.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (20, 'PARAM_CH1_EQBAND3_type', 'EQ1.MidHigh.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (21, 'PARAM_CH1_EQBAND3_frequency', 'EQ1.MidHigh.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (22, 'PARAM_CH1_EQBAND3_gain', 'EQ1.MidHigh.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (23, 'PARAM_CH1_EQBAND3_q', 'EQ1.MidHigh.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (24, 'PARAM_CH1_EQBAND4_type', 'EQ1.High.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (25, 'PARAM_CH1_EQBAND4_frequency', 'EQ1.High.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (26, 'PARAM_CH1_EQBAND4_gain', 'EQ1.High.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (27, 'PARAM_CH1_EQBAND4_q', 'EQ1.High.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (28, 'PARAM_CH2_fxSend', 'FXSend2', 'Level', 1000, -141, 0, 0, 1, 1),
    (29, 'PARAM_CH2_pan', 'Pan2', 'Pan', 1000, -63, 63, 0, 1, 1),
    (30, 'PARAM_CH2_EQ_hpfOn', 'HPF2.On', 'OnOff', 1000, 0, 0, 0, 0, 1),
    (31, 'PARAM_CH2_EQBAND5_frequency', 'HPF2.Frequency', 'PEQFrequency', 1, 0, 59, 0, 1, 1000),
    (32, 'PARAM_CH2_COMP_on', 'Comp2.On', 'OnOff', 1000, 0, 0, 0, 0, 1),
    (33, 'PARAM_CH2_COMP_threshold', 'Comp2.Threshold', 'COMPThreshold', 1000, -60, 0, 0, 1, 1),
    (34, 'PARAM_CH2_COMP_ratio', 'Comp2.Ratio', 'COMPRatio', 1, 0, 14, 0, 1, 1),
    (35, 'PARAM_CH2_COMP_gain', 'Comp2.Gain', 'PEQGain', 100, 0, 180, 20, 1, 10),
    (36, 'PARAM_CH2_COMP_attack', 'Comp2.Attack', 'COMPAttack', 1000, 1, 100, 0, 1, 1),
    (37, 'PARAM_CH2_COMP_release', 'Comp2.Release', 'COMPRelease', 1000, 0, 10000, 0, 1, 1),
    (38, 'PARAM_CH2_EQ_on', 'EQ2.On', 'OnOff', 1000, 0, 0, 0, 0, 1),
    (39, 'PARAM_CH2_EQBAND1_type', 'EQ2.Low.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (40, 'PARAM_CH2_EQBAND1_frequency', 'EQ2.Low.Freq', 'PEQFrequency', 1, 0, 120, 0, 1, 1000),
    (41, 'PARAM_CH2_EQBAND1_gain', 'EQ2.Low.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (42, 'PARAM_CH2_EQBAND1_q', 'EQ2.Low.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (43, 'PARAM_CH2_EQBAND2_type', 'EQ2.MidLow.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (44, 'PARAM_CH2_EQBAND2_frequency', 'EQ2.MidLow.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (45, 'PARAM_CH2_EQBAND2_gain', 'EQ2.MidLow.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (46, 'PARAM_CH2_EQBAND2_q', 'EQ2.MidLow.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (47, 'PARAM_CH2_EQBAND3_type', 'EQ2.MidHigh.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (48, 'PARAM_CH2_EQBAND3_frequency', 'EQ2.MidHigh.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (49, 'PARAM_CH2_EQBAND3_gain', 'EQ2.MidHigh.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (50, 'PARAM_CH2_EQBAND3_q', 'EQ2.MidHigh.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (51, 'PARAM_CH2_EQBAND4_type', 'EQ2.High.Type', 'PEQType', 1000, 0, 4, 0, 1, 1),
    (52, 'PARAM_CH2_EQBAND4_frequency', 'EQ2.High.Freq', 'PEQFrequency', 1, 0, 68, 0, 1, 1000),
    (53, 'PARAM_CH2_EQBAND4_gain', 'EQ2.High.Gain', 'PEQGain', 100, -180, 180, 0, 1, 10),
    (54, 'PARAM_CH2_EQBAND4_q', 'EQ2.High.Q', 'PEQQ', 1, 0, 40, 0, 1, 1000),
    (55, 'PARAM_Reverb_revTime', 'Rev.RevTime', 'RevRevTime', 100, 3, 300, 28, 1, 1),
    (56, 'PARAM_Reverb_diffusion', 'Rev.Diffusion', 'Dummy', 1000, 0, 10, 10, 1, 1),
    (57, 'PARAM_Reverb_hpf', 'Rev.HPF CUT', 'PEQFrequency', 1, 0, 104, 0, 1, 1000),
    (58, 'PARAM_Reverb_lpf', 'Rev.LPF CUT', 'PEQFrequency', 1, 0, 42, 0, 1, 1000),
    (59, 'PARAM_Reverb_revDelay', 'Rev.RevDelay', 'RevDelay', 100, 1, 993, 32, 1, 1),
    (60, 'PARAM_Reverb_density', 'Rev.Density', 'Dummy', 1000, 0, 4, 4, 1, 1),
    (61, 'PARAM_Reverb_erBalance', 'Rev.E/R balance', 'Dummy', 1000, 1, 127, 99, 1, 1),
    (62, 'PARAM_Reverb_initialDelay', 'Rev.InitialDelay', 'RevDelay', 100, 1, 993, 158, 1, 1),
    (63, 'PARAM_Reverb_highDamp', 'Rev.HighDump', 'Dummy', 1000, 1, 8, 7, 1, 1),
    (64, 'PARAM_Reverb_fbLevel', 'Rev.F/B Level', 'Dummy', 1000, 59, 69, 64, 1, 1),
    (65, 'PARAM_Effect_OutputLevel', 'Rev.OutputLevel', 'Dummy', 1000, -124, 0, 0, 1, 1),
    (66, 'PARAM_CH2_AmpSimOn', 'Amp.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (67, 'PARAM_Amp_highLow', 'Amp.High', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (68, 'PARAM_Amp_gain', 'Amp.Gain', 'Dummy', 1000, 0, 100, 0, 1, 1),
    (69, 'PARAM_Amp_master', 'Amp.Master', 'Dummy', 1000, 0, 100, 0, 1, 1),
    (70, 'PARAM_Amp_treble', 'Amp.Treble', 'Dummy', 1000, 0, 100, 0, 1, 1),
    (71, 'PARAM_Amp_middle', 'Amp.Middle', 'Dummy', 1000, 0, 100, 0, 1, 1),
    (72, 'PARAM_Amp_bass', 'Amp.Bass', 'Dummy', 1000, 0, 100, 0, 1, 1),
    (73, 'PARAM_Amp_presence', 'Amp.Presence', 'Dummy', 1000, 0, 78, 0, 1, 1),
    (74, 'PARAM_Amp_outputLevel', 'Amp.OutputLevel', 'Dummy', 1000, 0, 127, 0, 1, 1),
    (75, 'PARAM_CH1_CompEqOn', 'CompEQ.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (76, 'PARAM_CH1_EffectSendOn', 'Effect1.On', 'OnOff', 1000, 0, 1, 0, 1, 1),
    (77, 'PARAM_CH2_EffectSendOn', 'Effect2.On', 'OnOff', 1000, 0, 0, 0, 0, 1),
    (78, 'PARAM_CH1_OutputLevel', 'Ch1OutputLevel', 'OnOff', 1, 0, 0, 0, 0, 1),
    (79, 'PARAM_CH2_OutputLevel', 'Ch2OutputLevel', 'OnOff', 1, 0, 0, 0, 0, 1),
    (80, 'PARAM_Reverb_DryWet', 'Rev.Dry/Wet', 'Level', 1000, -141, 0, 0, 1, 1),
    (81, 'PARAM_FootSwitchFunction', None, 'Dummy', 1000, 0, 2, 0, 1, 1),
)

METERS = (
    (0, 'METER_DUMMY'),
    (1, 'METER_CH1_Input'),
    (2, 'METER_CH2_Input'),
    (3, 'METER_CH1_CompGR'),
    (4, 'METER_CH2_CompGR'),
    (5, 'METER_CH1_Output'),
    (6, 'METER_CH2_Output'),
    (7, 'METER_Effect_L'),
    (8, 'METER_Effect_R'),
    (9, 'METER_MasterOut_L'),
    (10, 'METER_MasterOut_R'),
    (11, 'METER_CH1_Output_AG01'),
    (12, 'METER_Max'),
)

# CSV keys contained in each scene type (order = SceneDataFactory insertion order as dumped).
SCENE_TYPE_KEYS = {
    0: ('FXSend1', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.OutputLevel', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'CompEQ.On', 'Effect1.On', 'Effect2.On', 'Ch1OutputLevel', 'Ch2OutputLevel', 'Rev.Dry/Wet', 'Category', 'ModelBitmap'),
    1: ('FXSend1', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.OutputLevel', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'CompEQ.On', 'Effect1.On', 'Effect2.On', 'Rev.Dry/Wet', 'Category', 'ModelBitmap'),
    2: ('FXSend1', 'Effect1.On', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.Dry/Wet', 'CompEQ.On', 'Category', 'ModelBitmap'),
    3: ('FXSend1', 'Effect1.On', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.Dry/Wet', 'CompEQ.On', 'Category', 'ModelBitmap'),
    4: ('FXSend1', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'Category', 'ModelBitmap'),
    5: ('FXSend1', 'Pan1', 'HPF1.On', 'HPF1.Frequency', 'Comp1.On', 'Comp1.Threshold', 'Comp1.Ratio', 'Comp1.Gain', 'Comp1.Attack', 'Comp1.Release', 'EQ1.On', 'EQ1.Low.Type', 'EQ1.Low.Freq', 'EQ1.Low.Gain', 'EQ1.Low.Q', 'EQ1.MidLow.Type', 'EQ1.MidLow.Freq', 'EQ1.MidLow.Gain', 'EQ1.MidLow.Q', 'EQ1.MidHigh.Type', 'EQ1.MidHigh.Freq', 'EQ1.MidHigh.Gain', 'EQ1.MidHigh.Q', 'EQ1.High.Type', 'EQ1.High.Freq', 'EQ1.High.Gain', 'EQ1.High.Q', 'Category', 'ModelBitmap'),
    6: ('FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'Category', 'ModelBitmap'),
    7: ('FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'Category', 'ModelBitmap'),
    8: ('FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'Category', 'ModelBitmap'),
    9: ('FXSend2', 'Pan2', 'HPF2.On', 'HPF2.Frequency', 'Comp2.On', 'Comp2.Threshold', 'Comp2.Ratio', 'Comp2.Gain', 'Comp2.Attack', 'Comp2.Release', 'EQ2.On', 'EQ2.Low.Type', 'EQ2.Low.Freq', 'EQ2.Low.Gain', 'EQ2.Low.Q', 'EQ2.MidLow.Type', 'EQ2.MidLow.Freq', 'EQ2.MidLow.Gain', 'EQ2.MidLow.Q', 'EQ2.MidHigh.Type', 'EQ2.MidHigh.Freq', 'EQ2.MidHigh.Gain', 'EQ2.MidHigh.Q', 'EQ2.High.Type', 'EQ2.High.Freq', 'EQ2.High.Gain', 'EQ2.High.Q', 'Amp.On', 'Amp.High', 'Amp.Gain', 'Amp.Master', 'Amp.Treble', 'Amp.Middle', 'Amp.Bass', 'Amp.Presence', 'Amp.OutputLevel', 'Category', 'ModelBitmap'),
    10: ('Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Effect1.On', 'Effect2.On', 'Rev.Dry/Wet', 'Category', 'ModelBitmap'),
    11: ('Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.Dry/Wet', 'Category', 'ModelBitmap'),
    12: ('Rev.RevTime', 'Rev.Diffusion', 'Rev.HPF CUT', 'Rev.LPF CUT', 'Rev.RevDelay', 'Rev.Density', 'Rev.E/R balance', 'Rev.InitialDelay', 'Rev.HighDump', 'Rev.F/B Level', 'Rev.Dry/Wet', 'Category', 'ModelBitmap'),
}

P_ID, P_QML, P_KEY, P_EXPR, P_SCALE, P_MIN, P_MAX, P_INIT, P_STEP, P_SCALING = range(10)
ID_BY_QML = {p[P_QML]: p[P_ID] for p in PARAMS}
ID_BY_KEY = {p[P_KEY]: p[P_ID] for p in PARAMS if p[P_KEY]}
PARAM_MAX = 82          # enum value "RARAM_Max" (sic)
ID_COMP_EQ_ON = 75      # PARAM_CH1_CompEqOn: always forwarded, even when unchanged

# ----------------------------------------------------------------------------------------------
# Stored integer <-> CSV text
# ----------------------------------------------------------------------------------------------
def _f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]

def csv_to_stored(text):
    """Scene load: stored = (int)trunc((float)(strtod(text) * 1000.0))."""
    return int(_f32(float(text) * 1000.0))

def stored_to_csv(stored):
    """Scene save: "%.3f" of (float)stored / 1000 (see presets-and-scenes.md)."""
    return '%.3f' % (stored / 1000.0)

def bridge_value(pid, stored):
    """RascalModelBridge::value(): C integer division (truncates toward zero)."""
    s = PARAMS[pid][P_SCALE]
    q = abs(stored) // s
    return q if stored >= 0 else -q

def bridge_to_stored(pid, v):
    return v * PARAMS[pid][P_SCALE]

# ----------------------------------------------------------------------------------------------
# Display tables
# ----------------------------------------------------------------------------------------------
_FREQ_HZ_TEXT = (
    '20.0 21.2 22.4 23.6 25.0 26.5 28.0 30.0 31.5 33.5 35.5 37.5 40.0 42.5 45.0 47.5 50.0 53.0 56.0 60.0 '
    '63.0 67.0 71.0 75.0 80.0 85.0 90.0 95.0 '
    '100 106 112 118 125 132 140 150 160 170 180 190 200 212 224 236 250 265 280 300 315 335 355 375 '
    '400 425 450 475 500 530 560 600 630 670 710 750 800 850 900 950').split()
_FREQ_KHZ_TEXT = (
    '1.00 1.06 1.12 1.18 1.25 1.32 1.40 1.50 1.60 1.70 1.80 1.90 2.00 2.12 2.24 2.36 2.50 2.65 2.80 3.00 '
    '3.15 3.35 3.55 3.75 4.00 4.25 4.50 4.75 5.00 5.30 5.60 6.00 6.30 6.70 7.10 7.50 8.00 8.50 9.00 9.50 '
    '10.0 10.6 11.2 11.8 12.5 13.2 14.0 15.0 16.0 17.0 18.0 19.0 20.0').split()
# (raw mHz, text) -- 121 entries
FREQ_TABLE = tuple([(int(round(float(t) * 1000)), t + 'Hz') for t in _FREQ_HZ_TEXT] +
                   [(int(round(float(t) * 1000000)), t + 'kHz') for t in _FREQ_KHZ_TEXT])
assert len(FREQ_TABLE) == 121

# slice (first, last) of FREQ_TABLE used by each frequency parameter
FREQ_SLICE = {13: (0, 120), 40: (0, 120),
              17: (52, 120), 21: (52, 120), 25: (52, 120), 44: (52, 120), 48: (52, 120), 52: (52, 120),
              4: (0, 59), 31: (0, 59), 57: (0, 104), 58: (68, 110)}

_Q_TEXT = ('0.1 0.11 0.125 0.14 0.16 0.18 0.2 0.22 0.25 0.28 0.32 0.35 0.4 0.45 0.5 0.56 0.63 0.7 0.8 0.9 '
           '1.0 1.1 1.25 1.4 1.6 1.8 2.0 2.2 2.5 2.8 3.2 3.5 4.0 4.5 5.0 5.6 6.3 7.0 8.0 9.0 10.0').split()
Q_TABLE = tuple((int(round(float(t) * 1000)), t) for t in _Q_TEXT)       # (raw Q*1000, text), 41 entries
assert len(Q_TABLE) == 41

RATIO_INF_TEXT = 'INF : 1'
RATIO_TABLE = ((1100, '1.1 : 1'), (1300, '1.3 : 1'), (1500, '1.5 : 1'), (1700, '1.7 : 1'), (2000, '2.0 : 1'),
               (2500, '2.5 : 1'), (3000, '3.0 : 1'), (3500, '3.5 : 1'), (4000, '4.0 : 1'), (5000, '5.0 : 1'),
               (6000, '6.0 : 1'), (8000, '8.0 : 1'), (10000, '10.0 : 1'), (20000, '20.0 : 1'), (999999, RATIO_INF_TEXT))

PEQ_TYPE_TEXT = ('Preak / Dip', 'Low Shelv', 'High Shelv', 'High Pass', 'Low Pass')    # spelling as in the binary

def _table_for(pid):
    e = PARAMS[pid][P_EXPR]
    if e == 'PEQFrequency':
        lo, hi = FREQ_SLICE[pid]
        return FREQ_TABLE[lo:hi + 1]
    if e == 'PEQQ':
        return Q_TABLE
    return None

def _snap_down(table, raw):
    idx = 0
    for i, (r, _t) in enumerate(table):
        if r <= raw:
            idx = i
    return idx

# ----------------------------------------------------------------------------------------------
# Expressions
# ----------------------------------------------------------------------------------------------
def _cdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q

def _cmod(a, b):
    return a - _cdiv(a, b) * b

def _string(expr, v):
    if expr in ('Dummy', 'Value'):
        return '%d' % v
    if expr == 'OnOff':
        return 'ON' if v != 0 else 'OFF'
    if expr == 'Level':
        return '-INF' if v <= -141 else '%ddB' % v
    if expr == 'Pan':
        return 'C' if v == 0 else ('L%d' % -v if v < 0 else 'R%d' % v)
    if expr == 'COMPThreshold':
        return '%ddB' % v
    if expr in ('COMPAttack', 'COMPRelease'):
        return '%dms' % v
    if expr == 'PEQType':
        return PEQ_TYPE_TEXT[v] if 0 <= v <= 4 else PEQ_TYPE_TEXT[0]
    if expr == 'PEQGain':
        if v == 0:
            return '0dB'
        return '%s%d.%ddB' % ('-' if v < 0 else '', abs(v) // 10, abs(v) % 10)
    if expr == 'RevRevTime':
        return '%d.%ds' % (_cdiv(v, 10), _cmod(v, 10))
    if expr == 'RevDelay':
        return '%d.%dms' % (_cdiv(v, 10), _cmod(v, 10))
    raise ValueError(expr)

def translate(pid, v, etype=NUMBER):
    """Expression::translate(v, type) for scalar (non table) expressions."""
    expr = PARAMS[pid][P_EXPR]
    if etype == STRING:
        return _string(expr, v)
    if etype == BOOL:
        return v != 0
    if expr == 'OnOff':
        return 1 if v != 0 else 0
    return v

def expr_value(pid, bridge, etype=NUMBER):
    """Expression::value(bridgeValue, attribution, type) -> what YQParameterAccessor.value(type) returns."""
    expr = PARAMS[pid][P_EXPR]
    if expr in ('PEQFrequency', 'PEQQ'):
        table = _table_for(pid)
        idx = _snap_down(table, bridge)
        if etype == NUMBER:
            return table[idx][0]
        if etype == BOOL:
            return False
        if etype == STRING:
            return table[idx][1]
        return idx
    if expr == 'COMPRatio':
        idx = 0
        for i, (r, _t) in enumerate(RATIO_TABLE):
            if r == bridge:
                idx = i
        if etype == BOOL:
            return idx != 0
        if etype == STRING:
            return RATIO_TABLE[idx][1]
        return idx
    return translate(pid, bridge, etype)

def expr_set_value(pid, v, etype=NUMBER):
    """Expression::setValue(v, attribution, type) -> bridge value handed to RascalModelBridge::setValue.
    Returns None where the original indexes out of bounds (undefined behaviour)."""
    expr = PARAMS[pid][P_EXPR]
    if expr in ('PEQFrequency', 'PEQQ'):
        table = _table_for(pid)
        if etype == INDEX:
            return table[v][0] if 0 <= v < len(table) else None
        if etype == NUMBER:
            return table[_snap_down(table, v)][0]
        return 0
    if expr == 'COMPRatio':
        return RATIO_TABLE[v][0] if 0 <= v < len(RATIO_TABLE) else RATIO_TABLE[0][0]
    return v

def _attr_field(pid, field, etype):
    expr = PARAMS[pid][P_EXPR]
    raw = PARAMS[pid][field]
    if expr in ('PEQFrequency', 'PEQQ'):
        table = _table_for(pid)
        if etype == NUMBER:
            return table[raw][0]
        if etype == BOOL:
            return False
        if etype == STRING:
            return table[raw][1]
        return raw
    if expr == 'COMPRatio':
        return _ratio_attr(raw, etype)
    return translate(pid, raw, etype)

def _ratio_attr(raw, etype):
    # ExpressionCOMPRatio does not override initial/minimum/maximum: they go through translate(),
    # which formats tenths ("%d.%d : 1"), so minimum(STRING) is "0.0 : 1" and maximum(STRING) "1.4 : 1".
    if etype == BOOL:
        return raw != 0
    if etype == STRING:
        return '%d.%d : 1' % (_cdiv(raw, 10), _cmod(raw, 10))
    return raw

def expr_initial(pid, etype=NUMBER):
    return _attr_field(pid, P_INIT, etype)

def expr_minimum(pid, etype=NUMBER):
    return _attr_field(pid, P_MIN, etype)

def expr_maximum(pid, etype=NUMBER):
    return _attr_field(pid, P_MAX, etype)

def _plain(v, etype):
    if etype == BOOL:
        return v != 0
    if etype == STRING:
        return '%d' % v
    return v

def expr_step(pid, etype=NUMBER):
    return _plain(PARAMS[pid][P_STEP], etype)

def expr_scaling(pid, etype=NUMBER):
    return _plain(PARAMS[pid][P_SCALING], etype)

# ----------------------------------------------------------------------------------------------
# EQ limit tables ("eqLimit", CEQGAINLimit / CEQQLimit) and the pure normalisers
# ----------------------------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_limits = None

N_FREQ, N_GAIN, N_Q = 1025, 361, 41
# 1025-point log grid 20 Hz .. 20 kHz; the binary stores each point rounded to 6 decimals
FREQ_GRID = tuple(round(20.0 * 1000.0 ** (i / 1024.0), 6) for i in range(N_FREQ))
K_FREQ_INDEX = 1024.0 / math.log(1000.0)         # 148.23918315630996 (runtime constant at 0x102ce8578)
# DSP-side Q grid (g_QValueTbl): note 0.12 / 1.2 where the display table says 0.125 / 1.25
Q_GRID = (0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7,
          0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 2.8, 3.2, 3.5, 4.0, 4.5, 5.0, 5.6, 6.3, 7.0, 8.0,
          9.0, 10.0)
# g_psIirInitialParamTbl[channel][band]: (limit_set, default_freq, default_q, default_gain); same for both channels.
# band 0..3 = EQ bands 1..4 (Low, MidLow, MidHigh, High), band 4 = HPF ("band 5").
BAND_INIT = ((1, 125.0, 0.7, 0.0), (0, 1000.0, 0.7, 0.0), (0, 4000.0, 0.7, 0.0), (0, 10000.0, 0.7, 0.0),
             (1, 1000.0, 0.7071, 0.0))
FLT_MIN = 1.17549435e-38

def _load_limits():
    global _limits
    if _limits is None:
        d = os.path.join(_HERE, 'data')
        with open(os.path.join(d, 'eq_ui_limit_tables.json')) as f:
            meta = json.load(f)
        with open(os.path.join(d, 'eq_ui_limit_tables.bin.zlib'), 'rb') as f:
            blob = zlib.decompress(f.read())
        tabs = {}
        for name, (off, size) in meta['tables'].items():
            raw = blob[off:off + size]
            if name.startswith('gain'):
                tabs[name] = struct.unpack('<%dh' % (size // 2), raw)
            else:
                tabs[name] = struct.unpack('<%db' % size, raw)
        _limits = (tabs, {int(k): v for k, v in meta['slot'].items()})
    return _limits

def _slot(eq_type, band):
    tabs, slot = _load_limits()
    t = eq_type if 1 <= eq_type <= 4 else 0
    return slot[BAND_INIT[band][0]][t]

def gain_limits(eq_type, band, qi, fi):
    """(lo, hi) gain indices allowed at (q index, freq index); lo < 0 means "nothing allowed"."""
    tabs, _ = _load_limits()
    t = tabs['gain%d' % _slot(eq_type, band)]
    o = (qi * N_FREQ + fi) * 2
    return t[o], t[o + 1]

def q_limits(eq_type, band, fi, gi):
    tabs, _ = _load_limits()
    t = tabs['q%d' % _slot(eq_type, band)]
    o = (fi * N_GAIN + gi) * 2
    return t[o], t[o + 1]

def freq_index(f):
    if f >= 20000.0:
        return 1024
    if f <= 20.0:
        return 0
    return int(math.log(f * 0.05) * K_FREQ_INDEX + 0.5)

def gain_index(g):
    if g >= 18.0:
        return 360
    if g <= -18.0:
        return 0
    return int((g + 18.0) * 10.0 + 0.5)

def q_index(q):
    """eqLimit_GetQIndex: nearest entry of Q_GRID, ties go to the upper entry."""
    if q >= 10.0:
        return 40
    if q <= 0.01:
        return 0
    hi = 1
    while q >= Q_GRID[hi]:
        hi += 1
    lo = hi - 1
    return lo if (q - Q_GRID[lo]) < (Q_GRID[hi] - Q_GRID[lo]) * 0.5 else hi

def normalize_eq_q(f, g, q, eq_type, band):
    """normalizeEQQ(f, g, &q, type, ch, band) -> (ok, q)."""
    if eq_type != 0:
        q = BAND_INIT[band][2]
    lo, hi = q_limits(eq_type, band, freq_index(f), gain_index(g))
    if lo < 0:
        return False, q
    return True, min(Q_GRID[hi], max(Q_GRID[lo], q))

def normalize_eq_gain(f, g, q, eq_type, band):
    """normalizeEQGain(f, &g, q, type, ch, band) -> (ok, g)."""
    if eq_type in (3, 4):
        g = BAND_INIT[band][3]
    lo, hi = gain_limits(eq_type, band, q_index(q), freq_index(f))
    if lo < 0:
        return False, g
    return True, min(hi * 0.1 - 18.0, max(lo * 0.1 - 18.0, g))

def normalize_eq_frequency(f, g, q, eq_type, band, prev=0.0):
    """normalizeEQFrequency(&f, gain, q, type, ch, band, previous) -> (ok, f)."""
    qi = q_index(q)
    gi = gain_index(g)
    def valid(i):
        lo, hi = gain_limits(eq_type, band, qi, i)
        return lo <= gi <= hi
    fi = freq_index(f)
    if valid(fi):
        return True, f
    if prev > FLT_MIN:
        if f >= prev and fi > 0:
            for i in range(fi - 1, -1, -1):
                if valid(i):
                    return True, FREQ_GRID[i]
        if fi > 1023:
            return False, f
        for i in range(fi + 1, N_FREQ):
            if valid(i):
                return True, FREQ_GRID[i]
        return False, f
    d = 1
    while fi - d >= 0 or fi + d < N_FREQ:
        if fi + d < N_FREQ and valid(fi + d):
            return True, FREQ_GRID[fi + d]
        if fi - d >= 0 and valid(fi - d):
            return True, FREQ_GRID[fi - d]
        d += 1
    return False, f

def normalize_eq_from_type(f, g, q, eq_type, band):
    """normalizeEQParametersFromFilterType(&f, &g, &q, type, ch, band) -> (True, f, g, q)."""
    ok, q2 = normalize_eq_q(f, g, q, eq_type, band)
    if ok:
        return True, f, g, q2
    ok, g2 = normalize_eq_gain(f, g, q2, eq_type, band)
    if ok:
        return True, f, g2, q2
    ok, f2 = normalize_eq_frequency(f, g2, q2, eq_type, band, 0.0)
    if ok:
        return True, f2, g2, q2
    _set, df, dq, dg = BAND_INIT[band]
    return True, df, dg, dq

# ----------------------------------------------------------------------------------------------
# RascalParameterDB + RascalModelBridge write path
# ----------------------------------------------------------------------------------------------
# EQ band table (RascalModelBridge, 32 entries): for each channel/band the ids of type, freq, gain, q.
def eq_band_ids(channel, band):
    """channel 0/1, band 0..3 -> (type_id, freq_id, gain_id, q_id)."""
    base = (12, 39)[channel] + band * 4
    return base, base + 1, base + 2, base + 3

_EQ_ROLE = {}
for _ch in (0, 1):
    for _b in range(4):
        for _role, _pid in zip(('type', 'freq', 'gain', 'q'), eq_band_ids(_ch, _b)):
            _EQ_ROLE[_pid] = (_role, _ch, _b)

DIRTY_UI = 8        # mask used by agdsp_setParameter
DIRTY_LOAD = 3      # mask used by agdsp_loadScene

def round_down_freq(v):
    """RascalModelBridge::roundDownFreq (used only for the value passed to observers)."""
    if v > 18999999:
        return 19000000                      # sic: 20 kHz is never returned
    r = 20000
    for raw, _t in FREQ_TABLE[:119]:
        if raw <= v:
            r = raw
    return r

def round_up_freq(v):
    for raw, _t in FREQ_TABLE[:119]:
        if raw >= v:
            return raw
    return 19000000

def round_down_q(v):
    if v > 8999:
        return 9000                          # sic: 10.0 is never returned
    r = 100
    for raw, _t in Q_TABLE[:39]:
        if raw <= v:
            r = raw
    return r

def round_up_q(v):
    for raw, _t in Q_TABLE[:39]:
        if raw >= v:
            return raw
    return 9000


class ParameterStore:
    """RascalParameterDB + the write semantics of RascalModelBridge::setValue / CGRascalApp::agdsp_setParameter.

    `values[id]` are the stored ints (engineering value x 1000). `on_tx()` is called where the original
    calls SyncThread::syncRequest(); `on_changed(id)` where observers get onValueChanged.
    `normalize_comp` may be set to a callable(store, id, bridge_value) -> bool implementing
    RascalModelBridge::normalizeCompValues (compressor part); default: not handled.
    """
    def __init__(self):
        self.values = [0] * PARAM_MAX
        self.dirty = [0] * PARAM_MAX
        self.edited = {'ch1': False, 'ch2': False, 'reverb': False}
        self.normalize_comp = None
        self.on_tx = lambda: None
        self.on_changed = lambda pid: None
        self.log = []

    # --- RascalModelBridge::value / setValue ---------------------------------------------------
    def value(self, pid):
        return bridge_value(pid, self.values[pid])

    def set_value(self, pid, v):
        """RascalModelBridge::setValue(id, bridgeValue)."""
        if self._normalize_eq(pid, v):
            return
        if self.normalize_comp is not None and self.normalize_comp(self, pid, v):
            return
        self.set_stored(pid, v * PARAMS[pid][P_SCALE])

    # --- CGRascalApp::agdsp_setParameter(id, stored) --------------------------------------------
    def set_stored(self, pid, stored):
        if pid != ID_COMP_EQ_ON and self.values[pid] == stored:
            return
        if pid > 81:
            return
        if self.values[pid] != stored:
            self.values[pid] = stored
            self.dirty[pid] |= DIRTY_UI
        key = PARAMS[pid][P_KEY]
        if not self.edited['ch1'] and key in SCENE_TYPE_KEYS[4]:
            self.edited['ch1'] = True
        elif not self.edited['ch2'] and key in SCENE_TYPE_KEYS[8]:
            self.edited['ch2'] = True
        elif not self.edited['reverb'] and key in SCENE_TYPE_KEYS[11]:
            self.edited['reverb'] = True
        if pid == ID_COMP_EQ_ON:
            self.dirty[pid] |= DIRTY_UI
        self.on_tx()
        self.on_changed(pid)

    # --- RascalModelBridge::normalizeEQValues ---------------------------------------------------
    def _normalize_eq(self, pid, v):
        role = _EQ_ROLE.get(pid)
        if role is None:
            return False
        kind, ch, band = role
        t_id, f_id, g_id, q_id = eq_band_ids(ch, band)
        val = self.values
        if kind == 'type':
            f, g, q = val[f_id] / 1000.0, val[g_id] / 1000.0, val[q_id] / 1000.0
            _ok, f2, g2, q2 = normalize_eq_from_type(f, g, q, v, band)
            if f2 != f:
                self.set_stored(f_id, int(f2 * 1000.0))
            if g2 != g:
                self.set_stored(g_id, int(g2 * 1000.0))
            if q2 != q:
                self.set_stored(q_id, int(q2 * 1000.0))
            return False                      # the type itself is then written generically
        eq_type = int(val[t_id] / 1000.0)
        if kind == 'freq':
            g, q, prev = val[g_id] / 1000.0, val[q_id] / 1000.0, val[f_id] / 1000.0
            f = v / 1000.0
            ok, f2 = normalize_eq_frequency(f, g, q, eq_type, band, prev)
            if not ok:
                self.log.append('freq: limited by Previous value')
                self.on_changed(pid)          # UI re-reads the unchanged value
                return True
            if f2 == f:
                return False
            self.set_stored(f_id, int(f2 * 1000.0))
            self.on_changed(pid)
            return True
        if kind == 'q':
            f, g = val[f_id] / 1000.0, val[g_id] / 1000.0
            q = v / 1000.0
            ok, q2 = normalize_eq_q(f, g, q, eq_type, band)
            if not ok:
                self.on_changed(pid)
                return True
            if q2 == q:
                return False
            self.set_stored(q_id, int(q2 * 1000.0))
            self.on_changed(pid)
            return True
        # gain: v is tenths of a dB
        f, q = val[f_id] / 1000.0, val[q_id] / 1000.0
        g = v / 10.0
        ok, g2 = normalize_eq_gain(f, g, q, eq_type, band)
        if not ok:
            self.on_changed(pid)
            return True
        if g2 == g:
            return False
        self.set_stored(g_id, int(g2 * 1000.0))
        self.on_changed(pid)
        return True

# ----------------------------------------------------------------------------------------------
# Scene / library CSV files
# ----------------------------------------------------------------------------------------------
SCENE_FILE_FORMAT = {
    0: 'scene_system_%02d.csv', 1: 'scene_user_%02d.csv',
    2: 'ch1_easy_lib_system_%02d.csv', 3: 'ch1_easy_lib_user_%02d.csv',
    4: 'ch1_detail_lib_system_%02d.csv', 5: 'ch1_detail_lib_user_%02d.csv',
    6: 'ch2_easy_lib_system_%02d.csv', 7: 'ch2_easy_lib_user_%02d.csv',
    8: 'ch2_detail_lib_system_%02d.csv', 9: 'ch2_detail_lib_user_%02d.csv',
    10: 'rev_easy_lib_system_%02d.csv', 11: 'rev_detail_lib_system_%02d.csv', 12: 'rev_detail_lib_user_%02d.csv'}
SCENE_IS_USER = {0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 1, 6: 0, 7: 1, 8: 0, 9: 1, 10: 0, 11: 0, 12: 1}
SCENE_DEFAULT_NAME = {1: 'User Scene', 3: 'CH1 easy libray', 5: 'CH1 detail library', 7: 'CH2 easy libray',
                      9: 'CH2 detail library', 12: 'Rev detail library'}
MODEL_BITMAP_DEFAULT = 0xffffffff

def scene_id(scene_type, index):
    return (scene_type << 16) | index

def scene_filename(scene_type, index):
    return SCENE_FILE_FORMAT[scene_type] % index

def _strtod(text):
    """C strtod() prefix parse, as used for every CSV cell."""
    import re
    s = text.lstrip(' \t\n\v\f\r')
    m = re.match(r'[+-]?(?:0[xX](?:[0-9a-fA-F]+\.?[0-9a-fA-F]*|\.[0-9a-fA-F]+)(?:[pP][+-]?\d+)?'
                 r'|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|[iI][nN][fF](?:[iI][nN][iI][tT][yY])?|[nN][aA][nN])', s)
    if not m:
        return 0.0
    t = m.group(0)
    if 'x' in t.lower() and not t.lower().lstrip('+-').startswith(('inf', 'nan')):
        return float.fromhex(t)
    return float(t)

def parse_csv(data):
    """CSVSheet parser. `data` is the file content (str). Returns a list of rows of cell texts,
    padded to a rectangle. Reproduces the quirks of the original (see presets-and-scenes.md 4.4)."""
    n = len(data)
    rows, row, pos = [], [], 0
    if n == 0:
        return []
    while pos < n:
        if data[pos] == '"':
            i, out, term = pos + 1, [], None
            while True:
                if i >= n:
                    term = 'eof'
                    break
                c = data[i]
                if c == '"':
                    nxt = data[i + 1] if i + 1 < n else ''
                    if nxt == '"':
                        out.append('"')
                        i += 2
                        continue
                    if nxt == '':
                        term, i = 'eof', i + 1
                        break
                    if nxt == ',':
                        term, i = ',', i + 2
                        break
                    if nxt == '\n':
                        term, i = '\n', i + 2
                        break
                    if nxt == '\r':
                        if i + 2 < n and data[i + 2] == '\n':
                            term, i = '\n', i + 3
                        else:
                            term, i = ',', i + 2
                        break
                    out.append('"')
                    i += 1
                    continue
                out.append(c)
                i += 1
            text, pos = ''.join(out), i
        else:
            i = pos
            while i < n and data[i] not in ',\n':
                i += 1
            text = data[pos:i]
            if i >= n:
                term, pos = 'eof', i
            else:
                term, pos = data[i], i + 1
                if term == '\n' and text.endswith('\r'):
                    text = text[:-1]
        row.append(text)
        if term == '\n':
            rows.append(row)
            row = []
        elif term == 'eof':
            row.append('')          # quirk: extra empty cell when the file does not end with LF
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    width = max(len(r) for r in rows) if rows else 0
    return [r + [''] * (width - len(r)) for r in rows]

class Scene:
    """SceneData: name, category, modelBitmap and {csv key: stored int or None (unset)}."""
    def __init__(self, scene_type):
        self.type = scene_type
        self.name = SCENE_DEFAULT_NAME.get(scene_type, '')
        self.category = 0
        self.model_bitmap = 6 if scene_type in (7, 9) else MODEL_BITMAP_DEFAULT
        self.model_bitmap_set = scene_type in (7, 9)
        self.params = {k: None for k in SCENE_TYPE_KEYS[scene_type] if k not in ('Category', 'ModelBitmap')}

def load_scene(scene_type, data):
    """SceneDataFile::load on file content. Returns a Scene, or None on error (0x80000000)."""
    rows = parse_csv(data)
    if len(rows) != 2:
        return None
    sc = Scene(scene_type)
    header, values = rows
    for col, key in enumerate(header):
        if col == 0:
            if key == ';Name':
                sc.name = values[0]
            continue
        v = _strtod(values[col])
        if key == 'Category':
            sc.category = int(v) & 0xffffffff
        elif key == 'ModelBitmap':
            sc.model_bitmap = int(v) & 0xffffffff
            sc.model_bitmap_set = True
        elif key in sc.params:
            sc.params[key] = int(_f32(v * 1000.0))
    return sc

def save_scene(sc):
    """SceneDataFile::save -> file content (str)."""
    keys = sorted(SCENE_TYPE_KEYS[sc.type], key=lambda k: k.encode('utf-8'))
    cells = []
    for k in keys:
        if k == 'Category':
            cells.append('%.3f' % sc.category)
        elif k == 'ModelBitmap':
            cells.append('%.3f' % (sc.model_bitmap / 1000.0) if sc.model_bitmap_set else '')
        else:
            v = sc.params[k]
            cells.append('' if v is None else '%.3f' % (v / 1000.0))
    name = sc.name
    if ',' in name:
        name = '"' + name + '"'
    return ';Name,' + ','.join(keys) + '\n' + name + ',' + ','.join(cells) + '\n'

def apply_scene_to_store(sc, store):
    """agdsp_loadScene: copy every set parameter into the DB (dirty mask 3); unset keys leave the DB untouched."""
    for key, v in sc.params.items():
        if v is None or key not in ID_BY_KEY:
            continue
        pid = ID_BY_KEY[key]
        if store.values[pid] != v:
            store.values[pid] = v
            store.dirty[pid] |= DIRTY_LOAD
    if sc.type in (2, 4):
        store.edited['ch1'] = False
    elif sc.type in (6, 8):
        store.edited['ch2'] = False
    elif sc.type in (10, 11):
        store.edited['reverb'] = False

def scene_from_store(scene_type, store, name=None):
    """agdsp_saveScene: copy the DB into a scene of the given type."""
    sc = Scene(scene_type)
    if name is not None:
        sc.name = name
    for key in sc.params:
        if key in ID_BY_KEY:
            sc.params[key] = store.values[ID_BY_KEY[key]]
    return sc


# ----------------------------------------------------------------------------------------------
# Preset list helpers (PresetList / SimpleModePresetData)
# ----------------------------------------------------------------------------------------------
MODEL_IDS = {'AG01': 0, 'AG03MK2': 1, 'AG06MK2': 2, 'AG03': 3, 'AG06': 4}
MODEL_NAMES = ('Yamaha AG01', 'Yamaha AG03MK2', 'Yamaha AG06MK2', 'AG03', 'AG06')      # AGProduct.modelName
MIDI_PORT_NAMES = ('AG01', 'AG03MK2', 'AG06MK2', 'AG03', 'AG06')                       # AGProduct.midiPortName
SCENE_SLOTS = {0: 1, 1: 10, 2: 18, 4: 21, 8: 26, 11: 4}       # cached slots per scene type; others: none
CURRENT_SCENE_ID = 0x10000
DATA_TYPE_SCENE_TYPES = {0: (0, 0), 1: (2, 3), 2: (4, 5), 3: (6, 7), 4: (8, 9), 5: (10, 12), 6: (11, 12)}
CH_CATEGORY_IMAGES = ('icon_ch_default_navy.svg', 'icon_dynamic_navy.svg', 'icon_condencer_navy.svg',
                      'icon_headset_navy.svg', 'icon_EG_navy.svg', 'icon_AG_navy.svg', 'icon_EB_navy.svg',
                      'icon_user_navy.svg')                    # prefix "qrc:/image/"
REV_CATEGORY_IMAGES = ('icon_rev_default_navy.svg', 'icon_hall_navy.svg', 'icon_stage_navy.svg',
                       'icon_room_navy.svg', 'icon_user_navy.svg')

def to_model_id(model_name):
    """PresetList::toModelID: exact match on AGProduct.modelName; None if unknown."""
    return MODEL_NAMES.index(model_name) if model_name in MODEL_NAMES else None

def model_visible(model_bitmap, model_id):
    return (model_bitmap & (1 << model_id)) != 0

def preset_titles(label_name):
    """PresetElement upperTitle / lowerTitle."""
    parts = label_name.split('/')
    return parts[0], (parts[1] if len(parts) >= 2 else '')

def one_line_title(label_name):
    upper, lower = preset_titles(label_name)
    return upper + (' / ' if upper and lower else '') + lower

_VOCAL = {'Voice Low': 0, 'Voice Middle': 1, 'Voice High': 2}
_MIC = {'Dynamic': 0, 'Condenser': 1, 'Headset': 2}
_CONTENT = {'Speech': 0, 'Sing': 1}

def simple_mode_triple(label_name):
    """(vocal, microphone, content) of a ch1_easy preset name 'Voice X/Content/Mic'. Raises where the original asserts."""
    parts = label_name.split('/')
    if len(parts) != 3:
        raise AssertionError('items.length() == 3')
    return _VOCAL[parts[0]], _MIC[parts[2]], _CONTENT[parts[1]]

def simple_mode_recall_index(element_names, vocal, microphone, content):
    """SimpleModePresetData::recall: index (in the model-filtered list) of the first match, or None."""
    for i, name in enumerate(element_names):
        if simple_mode_triple(name) == (vocal, microphone, content):
            return i
    return None
