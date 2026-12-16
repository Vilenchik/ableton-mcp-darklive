"""Serum 2 state schema: module names, parameter ids, mod sources, FX types and units.

Everything here was read from Serum 2's own files (626 factory presets, 240 FX chains) and
calibrated on Serum 2.0.23 in Live 12.4.6 by loading known plain values and reading the VST3
display. Full write-up: ``docs/SERUM2_STATE.md``.

Ids: a VST3 ParameterId is ``block * 1000000 + instance * 1000 + index`` and ``index`` is the
``destModuleParamID`` of a mod-matrix slot. Oscillator indexes >= 33 belong to the oscillator's
sub-module (``WTOsc`` / ``NoiseOsc`` / ``SubOsc``) at ``index - 33``.
"""

from __future__ import annotations

import math

# --------------------------------------------------------------------------------------
# modules
# --------------------------------------------------------------------------------------

#: oscillator slots -> Oscillator<n>
OSC_SLOTS = {"a": 0, "b": 1, "c": 2, "noise": 3, "n": 3, "sub": 4, "s": 4}
OSC_LABEL = {0: "A", 1: "B", 2: "C", 3: "Noise", 4: "Sub"}

#: Oscillator<n>.plainParams index -> kParam name (dest ids of the mod matrix)
OSC_PARAMS = {
    0: "Enable", 1: "Volume", 2: "Pan", 3: "Octave", 4: "Pitch", 5: "Fine", 6: "CoarsePit",
    7: "PitchRatio", 8: "HzOffset", 9: "PitchTrack", 10: "Start", 11: "End", 12: "Reverse",
    13: "ScanRate", 14: "ScanBPMRate", 16: "Position", 17: "LoopStart", 18: "LoopEnd",
    19: "LoopCrossfade", 20: "LoopMode", 24: "Unison", 25: "UnisonStack", 26: "Detune",
    27: "DetuneWid", 28: "UnisonStereo", 29: "UnisonSpan", 30: "RandomStart",
    31: "UnisonWarp", 32: "UnisonWarp2",
}
WTOSC_PARAMS = {
    0: "Warp", 1: "WarpVar", 2: "WarpMenu", 3: "Warp2", 4: "WarpVar2", 5: "WarpMenu2",
    6: "TablePos", 7: "UnisonWTPos", 8: "InitialPhase", 9: "RandomPhase",
}
NOISEOSC_PARAMS = {0: "Color", 1: "Fine", 2: "InitialPhase", 3: "RandomPhase"}
SUBOSC_PARAMS = {0: "Shape", 1: "InitialPhase", 2: "ContiguousPhase"}
FILTER_PARAMS = {
    0: "Enable", 1: "Wet", 2: "Type", 3: "Freq", 4: "Reso", 5: "Drive", 6: "Var", 7: "Stereo",
    8: "LevelOut", 9: "X", 10: "Y",
}
ENV_PARAMS = {
    0: "Attack", 1: "Hold", 2: "Decay", 3: "Sustain", 4: "Release", 5: "Curve1", 6: "Curve2",
    7: "Curve3", 8: "Start", 9: "End",
}
LFO_PARAMS = {0: "Rate", 1: "Smooth", 2: "Rise", 3: "Delay", 4: "Phase"}
MACRO_PARAMS = {0: "Value"}
ROUTING_PARAMS = {0: "FilterBalance", 1: "FXBus1Level", 2: "FXBus2Level"}
GLOBAL_PARAMS = {
    0: "MasterVolume", 1: "MasterTuning", 2: "VoiceAmp", 3: "PortamentoTime",
    4: "PortamentoCurve", 5: "BendRangeUp", 6: "BendRangeDn", 8: "ModWheel", 10: "MonoToggle",
    11: "Legato", 12: "PortaAlways", 13: "PortaScaled", 14: "Swing", 15: "SwingDiv",
    16: "Transpose", 18: "DirectVol", 19: "FXBus1Vol", 20: "FXBus2Vol",
}
VOICEPANEL_PARAMS = {58: "GlobalScalingEnvTime", 59: "GlobalScalingLfoTime"}

#: RoutingSlot<n>: oscillators, then the two filters
ROUTING_SLOTS = {"a": 0, "b": 1, "c": 2, "noise": 3, "n": 3, "sub": 4, "s": 4,
                 "filter 1": 5, "filter1": 5, "f1": 5, "filter 2": 6, "filter2": 6, "f2": 6}
ROUTING_DEST = {"filter": "kRoutingDestFilter", "direct": "kRoutingDestDirect",
                "none": "kRoutingDestNone", "off": "kRoutingDestNone",
                "master": "kRoutingDestMaster", "main": "kRoutingDestMaster"}

# --------------------------------------------------------------------------------------
# mod matrix sources: source = [main, aux]
# --------------------------------------------------------------------------------------

MOD_SOURCES: dict[str, int] = {"none": 0, "mod wheel": 1, "modwheel": 1, "mw": 1,
                               "velocity": 16, "velo": 16, "vel": 16,
                               "note": 17, "key": 17, "note #": 17, "keytrack": 17,
                               "aftertouch": 18, "at": 18}
for _i in range(4):
    MOD_SOURCES["env %d" % (_i + 1)] = 2 + _i
for _i in range(10):
    MOD_SOURCES["lfo %d" % (_i + 1)] = 6 + _i
for _i in range(8):
    MOD_SOURCES["macro %d" % (_i + 1)] = 25 + _i
SOURCE_LABEL = {v: k.title().replace("Lfo", "LFO") for k, v in MOD_SOURCES.items()
                if k in ("mod wheel", "velocity", "note", "aftertouch") or k[-1].isdigit()}
#: codes read from presets but not confirmed in the Serum GUI
UNVERIFIED_SOURCES = {18}

# --------------------------------------------------------------------------------------
# FX
# --------------------------------------------------------------------------------------

FX_TYPES = {
    "FXDistortion": 0, "FXFlanger": 1, "FXPhaser": 2, "FXChorus": 3, "FXDelay": 4,
    "FXComp": 5, "FXReverb": 6, "FXEQ": 7, "FXFilter": 8, "FXHyperD": 9, "FXBode": 10,
    "FXConv": 11, "FXUtils": 12, "FXSplit": 13, "FXSplit3": 14, "FXSplitMS": 15,
}
FX_ALIASES = {
    "distortion": "FXDistortion", "dist": "FXDistortion", "flanger": "FXFlanger",
    "phaser": "FXPhaser", "chorus": "FXChorus", "delay": "FXDelay", "comp": "FXComp",
    "compressor": "FXComp", "multiband": "FXComp", "reverb": "FXReverb", "verb": "FXReverb",
    "eq": "FXEQ", "filter": "FXFilter", "hyper": "FXHyperD", "hyperdimension": "FXHyperD",
    "hyper/dimension": "FXHyperD", "dimension": "FXHyperD", "bode": "FXBode",
    "frequency shifter": "FXBode", "freqshift": "FXBode", "convolve": "FXConv",
    "convolution": "FXConv", "conv": "FXConv", "utility": "FXUtils", "utils": "FXUtils",
    "splitter": "FXSplit", "split": "FXSplit", "split3": "FXSplit3", "splitms": "FXSplitMS",
}
FX_RACKS = {"main": 0, "bus1": 1, "bus 1": 1, "bus2": 2, "bus 2": 2}
FX_RACK_LABEL = {0: "main", 1: "bus1", 2: "bus2"}
#: modules whose entry carries an LFO phase
FX_LFOPHASOR = {"FXChorus", "FXFlanger", "FXPhaser"}

#: FX parameter index (mod-matrix dest id) -> kParam name
FX_PARAMS = {
    "FXDistortion": {1: "Wet", 2: "Drive", 3: "LPHP", 5: "Freq", 6: "BW", 8: "LevelOut",
                     9: "NumStages"},
    "FXFlanger": {1: "Wet", 3: "Rate", 4: "Depth", 5: "Feedback", 6: "Width", 7: "LevelOut"},
    "FXPhaser": {1: "Wet", 3: "Rate", 4: "Depth", 5: "Depth2", 6: "Freq", 7: "Feedback",
                 9: "LevelOut"},
    "FXChorus": {1: "Wet", 3: "Rate", 4: "Delay", 5: "Delay2", 6: "Depth", 7: "Feedback",
                 8: "Filt", 9: "LevelOut"},
    "FXDelay": {1: "Wet", 2: "Freq", 3: "BW", 5: "Link", 6: "TimeL", 7: "TimeR", 9: "Feedback",
                10: "OffsetL", 11: "OffsetR", 12: "LevelOut"},
    "FXComp": {1: "Wet", 2: "Thresh", 3: "Ratio", 5: "Release", 6: "Makeup", 10: "ThreshUD2",
               11: "LevelOut", 13: "XoverHi", 14: "Gain0", 15: "Gain1", 16: "Gain2",
               17: "RatioBelow", 20: "Ratio2", 22: "RatioBelow1", 23: "RatioBelow2"},
    "FXReverb": {1: "Wet", 2: "Size", 3: "Delay", 4: "Freq", 5: "Feedback", 6: "FreqB",
                 7: "Width", 10: "LevelOut", 11: "VintageScale"},
    "FXEQ": {1: "Freq1", 2: "Freq2", 3: "Reso1", 4: "Reso2", 5: "Gain1", 6: "Gain2",
             9: "LevelOut"},
    "FXFilter": {1: "Wet", 3: "Freq", 4: "Reso", 5: "Drive", 6: "Var", 7: "Stereo",
                 8: "LevelOut", 9: "X", 10: "Y"},
    "FXHyperD": {1: "Wet", 2: "Rate", 3: "Detune", 6: "LevelOut", 7: "DimESize", 8: "DimEWet"},
    "FXBode": {1: "Wet", 3: "Shift", 4: "Range", 5: "LevelOut", 6: "DelayTime", 7: "Feedback",
               10: "OutputMix", 11: "OutputWidth", 12: "Blur"},
    "FXConv": {1: "Wet", 3: "LevelOut", 4: "Size", 6: "Decay", 7: "IpTrim", 8: "Tone",
               9: "Predelay"},
    "FXUtils": {1: "Wet", 2: "LevelOut", 3: "Width", 4: "Balance", 6: "LFXover", 7: "HPF",
                8: "LPF"},
    "FXSplit": {1: "Freq"}, "FXSplit3": {1: "Freq", 2: "Freq2"}, "FXSplitMS": {},
}

# --------------------------------------------------------------------------------------
# friendly parameter names (lower case, spaces/underscores ignored) -> kParam suffix
# --------------------------------------------------------------------------------------

OSC_ALIASES = {
    "on": "Enable", "enable": "Enable", "enabled": "Enable", "level": "Volume",
    "volume": "Volume", "vol": "Volume", "pan": "Pan", "octave": "Octave", "oct": "Octave",
    "semi": "Pitch", "semitones": "Pitch", "pitch": "Pitch", "fine": "Fine",
    "coarse": "CoarsePit", "coarsepitch": "CoarsePit", "crs": "CoarsePit", "sem": "Pitch",
    "ratio": "PitchRatio",
    "hzoffset": "HzOffset", "pitchtrack": "PitchTrack", "keytrack": "PitchTrack",
    "unison": "Unison", "voices": "Unison", "stack": "UnisonStack", "unisonstack": "UnisonStack",
    "detune": "Detune", "blend": "DetuneWid", "unisonblend": "DetuneWid",
    "width": "UnisonStereo", "unisonwidth": "UnisonStereo", "span": "UnisonSpan",
    "unisonspan": "UnisonSpan", "detunemode": "DetuneMode", "type": "Type",
    "randomstart": "RandomStart", "unisonwarp": "UnisonWarp", "unisonwarp2": "UnisonWarp2",
    "start": "Start", "end": "End", "reverse": "Reverse", "scanrate": "ScanRate",
    "position": "Position", "loopstart": "LoopStart", "loopend": "LoopEnd",
    "loopmode": "LoopMode", "loopcrossfade": "LoopCrossfade",
}
WT_ALIASES = {
    "wtpos": "TablePos", "position": "TablePos", "tablepos": "TablePos", "pos": "TablePos",
    "warp": "Warp", "warpamount": "Warp", "warpmode": "WarpMenu", "warpmenu": "WarpMenu",
    "warpvar": "WarpVar", "warp2": "Warp2", "warp2amount": "Warp2", "warp2mode": "WarpMenu2",
    "warpmenu2": "WarpMenu2", "warp2var": "WarpVar2", "warpvar2": "WarpVar2",
    "phase": "InitialPhase", "initialphase": "InitialPhase", "randomphase": "RandomPhase",
    "randphase": "RandomPhase", "rand": "RandomPhase", "unisonwtpos": "UnisonWTPos",
    "uniwtpos": "UnisonWTPos", "phasememory": "PhaseMemory",
}
NOISE_ALIASES = {"color": "Color", "noisepitch": "Color", "noisefine": "Fine",
                 "noisetype": "NoiseType", "oneshot": "OneShot",
                 "phase": "InitialPhase", "randomphase": "RandomPhase",
                 "randphase": "RandomPhase"}
SUB_ALIASES = {"shape": "Shape", "phase": "InitialPhase", "contiguousphase": "ContiguousPhase"}
FILTER_ALIASES = {
    "on": "Enable", "enable": "Enable", "enabled": "Enable", "type": "Type", "cutoff": "Freq",
    "freq": "Freq", "frequency": "Freq", "res": "Reso", "reso": "Reso", "resonance": "Reso",
    "q": "Reso", "drive": "Drive", "var": "Var", "fat": "Var", "mix": "Wet", "wet": "Wet",
    "drywet": "Wet", "stereo": "Stereo", "pan": "Stereo", "level": "LevelOut",
    "levelout": "LevelOut", "x": "X", "y": "Y", "keytrack": "KeyTrack", "pad": "Pad",
}
ENV_ALIASES = {
    "a": "Attack", "attack": "Attack", "atk": "Attack", "h": "Hold", "hold": "Hold",
    "d": "Decay", "decay": "Decay", "dec": "Decay", "s": "Sustain", "sustain": "Sustain",
    "sus": "Sustain", "r": "Release", "release": "Release", "rel": "Release",
    "attackcurve": "Curve1", "atkcurve": "Curve1", "curve1": "Curve1",
    "decaycurve": "Curve2", "deccurve": "Curve2", "curve2": "Curve2",
    "releasecurve": "Curve3", "relcurve": "Curve3", "curve3": "Curve3",
    "start": "Start", "end": "End", "beatsync": "BeatSync", "sync": "BeatSync",
    "legatoinverted": "LegatoInverted",
}
LFO_ALIASES = {
    "rate": "Rate", "speed": "Rate", "smooth": "Smooth", "rise": "Rise", "delay": "Delay",
    "phase": "Phase", "mode": "Mode", "type": "Type", "sync": "BeatSync",
    "beatsync": "BeatSync", "triplets": "Triplets", "triplet": "Triplets", "dotted": "Dotted",
    "anchored": "Anchored", "direction": "Direction", "mono": "Mono", "gridx": "GridX",
    "gridy": "GridY", "rate10x": "Rate10x", "swing": "Swing",
}
GLOBAL_ALIASES = {
    "volume": "MasterVolume", "mainvol": "MasterVolume", "mastervolume": "MasterVolume",
    "vol": "MasterVolume", "tuning": "GlobalTuning", "a4": "GlobalTuning",
    "amp": "VoiceAmp", "voiceamp": "VoiceAmp", "porta": "PortamentoTime",
    "portamento": "PortamentoTime", "portatime": "PortamentoTime", "glide": "PortamentoTime",
    "portacurve": "PortamentoCurve", "bendup": "BendRangeUp", "benddown": "BendRangeDn",
    "bendrangeup": "BendRangeUp", "bendrangedn": "BendRangeDn", "modwheel": "ModWheel",
    "mono": "MonoToggle", "legato": "Legato", "poly": "PolyCount", "polycount": "PolyCount",
    "voices": "PolyCount", "portaalways": "PortaAlways", "always": "PortaAlways",
    "portascaled": "PortaScaled", "scaled": "PortaScaled", "swing": "Swing",
    "swingdiv": "SwingDiv", "transpose": "Transpose", "directvol": "DirectVol",
    "direct": "DirectVol", "bus1vol": "FXBus1Vol", "bus2vol": "FXBus2Vol",
    "bus1dest": "FXBus1Dest", "bus2dest": "FXBus2Dest", "oversampling": "Oversampling",
    "quality": "Oversampling", "ultraonrender": "UseUltraOnRender",
    "voicepriority": "VoicePriority", "priority": "VoicePriority",
    "limitsamenote": "LimitSameNotePolyphony", "notelatch": "NoteLatch", "midiout": "MidiOut",
}
VOICE_ALIASES = {
    "randomdetune": "GlobalRandomOscDetune", "detunerandom": "GlobalRandomOscDetune",
    "oscdetunernd": "GlobalRandomOscDetune", "detune": "GlobalRandomOscDetune",
    "detune10x": "GlobalRandomOscDetune10x",
    "randompan": "GlobalRandomOscPan", "panrandom": "GlobalRandomOscPan",
    "pan": "GlobalRandomOscPan", "randomenv": "GlobalRandomEnvTime",
    "envrandom": "GlobalRandomEnvTime", "env": "GlobalRandomEnvTime",
    "randomcutoff": "GlobalRandomFilterCutoff", "cutoffrandom": "GlobalRandomFilterCutoff",
    "cutoff": "GlobalRandomFilterCutoff", "envscaling": "GlobalScalingEnvTime",
    "envtimescaling": "GlobalScalingEnvTime", "lfoscaling": "GlobalScalingLfoTime",
    "lfotimescaling": "GlobalScalingLfoTime", "lfoscalingsnap": "GlobalScalingLfoTimeSnap",
    "voicecount": "VoiceCount",
}
#: per-voice columns of the Voice Control panel: kParamVoice<n><column>
VOICE_COLUMNS = {"detune": "Detune", "pan": "Pan", "cutoff": "FilterCutoff",
                 "envtime": "EnvTime", "env": "EnvTime", "mod1": "Mod1", "mod2": "Mod2"}
ROUTING_ALIASES = {"balance": "FilterBalance", "filterbalance": "FilterBalance",
                   "bus1": "FXBus1Level", "bus2": "FXBus2Level", "dest": "RoutingDest",
                   "to": "RoutingDest", "output": "RoutingDest"}

#: FX friendly names; generic ones apply to every module that has the kParam
FX_COMMON_ALIASES = {"mix": "Wet", "wet": "Wet", "drywet": "Wet", "level": "LevelOut",
                     "out": "LevelOut", "levelout": "LevelOut", "enable": "Enable",
                     "sync": "BeatSync", "beatsync": "BeatSync"}
FX_ALIASES_BY_TYPE = {
    "FXDistortion": {"mode": "Mode", "type": "Mode", "drive": "Drive", "prepost": "PrePost",
                     "filter": "PrePost", "freq": "Freq", "bw": "BW", "lphp": "LPHP",
                     "stages": "NumStages"},
    "FXDelay": {"time": "TimeL", "timel": "TimeL", "timer": "TimeR", "left": "TimeL",
                "right": "TimeR", "feedback": "Feedback", "fb": "Feedback", "freq": "Freq",
                "bw": "BW", "link": "Link", "mode": "Mode", "offsetl": "OffsetL",
                "offsetr": "OffsetR", "hq": "HQ"},
    "FXReverb": {"type": "Type", "mode": "Type", "size": "Size", "predelay": "PreDelay",
                 "delay": "Delay", "lowcut": "Freq", "freq": "Freq", "damp": "FreqB",
                 "highcut": "FreqB", "freqb": "FreqB", "freqc": "FreqC", "width": "Width",
                 "feedback": "Feedback", "decay": "Feedback", "vintagescale": "VintageScale"},
    "FXChorus": {"rate": "Rate", "delay": "Delay", "delay1": "Delay", "delay2": "Delay2",
                 "depth": "Depth", "feedback": "Feedback", "filter": "Filt", "filt": "Filt",
                 "lpf": "Filt"},
    "FXFlanger": {"rate": "Rate", "depth": "Depth", "feedback": "Feedback", "width": "Width",
                  "phase": "Width"},
    "FXPhaser": {"rate": "Rate", "depth": "Depth", "depth2": "Depth2", "freq": "Freq",
                 "feedback": "Feedback", "poles": "NumPoles", "width": "Width",
                 "phase": "Width"},
    "FXComp": {"threshold": "Thresh", "thresh": "Thresh", "ratio": "Ratio",
               "attack": "Attack", "release": "Release", "makeup": "Makeup",
               "gain": "Makeup", "multiband": "Multiband", "low": "Gain0", "mid": "Gain1",
               "high": "Gain2", "xoverlow": "XoverLow", "xoverhi": "XoverHi"},
    "FXEQ": {"freq1": "Freq1", "freq2": "Freq2", "q1": "Reso1", "q2": "Reso2",
             "reso1": "Reso1", "reso2": "Reso2", "gain1": "Gain1", "gain2": "Gain2",
             "type1": "Type1", "type2": "Type2"},
    "FXFilter": {"type": "Type", "cutoff": "Freq", "freq": "Freq", "res": "Reso",
                 "reso": "Reso", "resonance": "Reso", "drive": "Drive", "var": "Var",
                 "stereo": "Stereo", "x": "X", "y": "Y"},
    "FXHyperD": {"rate": "Rate", "detune": "Detune", "unison": "Unison",
                 "size": "DimESize", "dimsize": "DimESize", "dimmix": "DimEWet",
                 "dimwet": "DimEWet", "retrig": "Retrig"},
    "FXBode": {"shift": "Shift", "range": "Range", "delay": "DelayTime",
               "delaytime": "DelayTime", "feedback": "Feedback", "mixout": "OutputMix",
               "outputmix": "OutputMix", "width": "OutputWidth", "blur": "Blur"},
    "FXConv": {"size": "Size", "decay": "Decay", "trim": "IpTrim", "tone": "Tone",
               "predelay": "Predelay", "attack": "Attack", "damping": "Damping"},
    "FXUtils": {"width": "Width", "balance": "Balance", "hpf": "HPF", "lowcut": "HPF",
                "lpf": "LPF", "highcut": "LPF", "monobass": "LFMono", "lfmono": "LFMono",
                "bassmono": "LFMono", "xover": "LFXover", "lfxover": "LFXover"},
    "FXSplit": {"freq": "Freq"}, "FXSplit3": {"freq": "Freq", "freq2": "Freq2"},
    "FXSplitMS": {},
}

# --------------------------------------------------------------------------------------
# enum values seen in Serum's own files (any other string is passed on with a warning)
# --------------------------------------------------------------------------------------

FILTER_TYPES = [
    "MgL6", "MgL12", "MgL18", "MgL24", "L6", "L12", "L18", "L24", "H6", "H12", "H18", "H24",
    "HP12", "LH12", "LadderMg", "LadderEMS", "LadderAcid", "DirtyMg", "Diffuser", "Reverb1",
    "CombP", "Combs", "Allpasses",
]
FILTER_TYPE_ALIASES = {
    "mglow6": "MgL6", "mglow12": "MgL12", "mglow18": "MgL18", "mglow24": "MgL24",
    "low6": "L6", "low12": "L12", "low18": "L18", "low24": "L24", "lp12": "L12",
    "lp24": "L24", "lp6": "L6", "lp18": "L18", "high6": "H6", "high12": "H12",
    "high18": "H18", "high24": "H24", "hp24": "H24", "hp18": "H18", "hp6": "H6",
    "laddermg": "LadderMg", "ladderems": "LadderEMS", "ladderacid": "LadderAcid",
    "acidladder": "LadderAcid", "dirtymg": "DirtyMg", "comb+": "CombP", "combp": "CombP",
    "combs": "Combs", "allpasses": "Allpasses", "diffuser": "Diffuser", "reverb": "Reverb1",
}
ENUMS = {
    "Distortion.Mode": ["kOverdrive", "kDownsample", "kTapeSat", "kDiode1", "kSoftClip",
                        "kDiode2", "kSoftSat", "kAsym", "kSineShaper", "kHardClip",
                        "kStompBox", "kZeroSquare", "kXShaper", "kSinFold"],
    "Reverb.Type": ["kHall", "kVintage", "kAbyss", "kSpace"],
    "WTOsc.WarpMenu": ["kSync", "kPD_OSC", "kFM_OSC", "kPD_SUB", "kDistTube", "kFM_SUB",
                       "kBendPos", "kPWM", "kFM_NOISE", "kBendPosNeg", "kPD_OSC2", "kBendNeg",
                       "kDistSoftSat", "kRM_OSC", "kFilterLPF", "kRM_SUB", "kRM_OSC2"],
    "Osc.UnisonStack": ["kOctave1", "kCenter12", "kOctaveFifth1", "kOctaveFifth2",
                        "kOctaveFifth3", "kOctave2", "kOctave3"],
    "Osc.DetuneMode": ["kDetuneRandom", "kDetuneSuper", "kDetuneExp", "kDetuneInv"],
    "Osc.LoopMode": ["kForward", "kPingPong", "kTailed", "kReverse"],
    "Osc.Type": ["kOsc_MultiSample", "kOsc_Sample", "kOsc_Granular", "kOsc_Spectral"],
    "SubOsc.Shape": ["kTriangle", "kRoundRect", "kSaw", "kSquare", "kPulse"],
    "NoiseOsc.NoiseType": ["White", "Geiger", "Pink", "Brown"],
    "LFO.Mode": ["Free", "Envelope"],
    "LFO.Type": ["Rossler", "Lorenz", "RandomSH", "Path"],
    "Global.VoicePriority": ["Low"],
    "Global.MidiOut": ["ClipPlayer", "Synth"],
    "WTOsc.PhaseMemory": ["kPerVoice", "kContiguous"],
}

# --------------------------------------------------------------------------------------
# LFO shapes (curveData), y = 0 is the top of the LFO window
# --------------------------------------------------------------------------------------

def _curve(xs: list[float], ys: list[float], curves: list[float] | None = None) -> dict:
    return {"curveVals": curves or [0.5] * len(xs), "numPoints": len(xs) - 1,
            "xVals": xs, "yVals": ys}


LFO_SHAPES = {
    "triangle": None,  # Serum's default curve
    "sine": _curve([0.0, 0.25, 0.5, 0.75, 1.0, 1.0], [0.5, 0.0, 0.5, 1.0, 0.5, 0.0],
                   [0.3, 0.7, 0.3, 0.7, 0.5, 0.5]),
    "square": _curve([0.0, 0.5, 0.5, 1.0, 1.0, 1.0], [0.0, 0.0, 1.0, 1.0, 0.0, 0.0]),
    "saw down": _curve([0.0, 0.0, 1.0], [1.0, 0.0, 1.0]),
    "saw up": _curve([0.0, 1.0, 1.0], [1.0, 0.0, 1.0]),
    "ramp up": _curve([0.0, 1.0, 1.0], [1.0, 0.0, 1.0]),
    "ramp down": _curve([0.0, 0.0, 1.0], [1.0, 0.0, 1.0]),
}
LFO_TYPES = {"chaos": "Lorenz", "lorenz": "Lorenz", "rossler": "Rossler",
             "random": "RandomSH", "s&h": "RandomSH", "sh": "RandomSH",
             "sample and hold": "RandomSH", "path": "Path"}
LFO_MODES = {"free": "Free", "env": "Envelope", "envelope": "Envelope", "trig": None,
             "retrig": None}

#: BeatSync LFO rate bands: (normalized start of the band, division). Plain rate 0..100 maps
#: to normalized = (plain / 100) ** 0.25; we take the middle of a band.
LFO_SYNC_BANDS = [
    (0.0, "32 bar"), (0.06, "16 bar"), (0.1325, "8 bar"), (0.2025, "4 bar"), (0.275, "2 bar"),
    (0.3475, "1 bar"), (0.4175, "1/2"), (0.49, "1/4"), (0.56, "1/8"), (0.6325, "1/16"),
    (0.7025, "1/32"), (0.775, "1/64"), (0.8475, "1/128"), (0.9175, "1/256"), (0.99, "fast"),
]

#: filter cutoff: plain is the normalized value, f = 8.1758 * 2 ** (x * 136.81 / 12), i.e.
#: 8.18 Hz .. 22.1 kHz (Live shows 22050 at 1.0). Fitted to Serum's own parameter display at
#: 11 points (0 .. 1) for every one of the 107 filter types: all share it except "Add Bass"
CUTOFF_BASE_HZ = 8.1758
CUTOFF_SPAN_SEMIS = 136.81
#: "Add Bass": f = 40 * (771 / 40) ** x (same 11-point read-out)
ADD_BASS_HZ = (40.0, 771.0)

# --------------------------------------------------------------------------------------
# value types
# --------------------------------------------------------------------------------------

#: the only kParams that hold strings (module key without its index -> kParam suffixes), read
#: from all factory presets of 2.0.23; every other kParam is a number, and Serum drops the
#: whole state when it meets a string there
STRING_PARAMS: dict[str, frozenset[str]] = {
    "ArpClip": frozenset({"PlaybackMode", "RangeWrapMode", "Shape", "StepAction",
                          "TransposeShape"}),
    "ClipPlayer": frozenset({"RecordMode"}),
    "FXDistortion": frozenset({"Mode"}),
    "FXFilter": frozenset({"Type"}),
    "FXReverb": frozenset({"Type"}),
    "Global": frozenset({"MidiOut", "VoicePriority"}),
    "GranularOsc": frozenset({"DensityMode", "LengthMode", "UnisonTrigPattern", "WarpMenu",
                              "WarpMenu2", "WindowShape", "YAxisAssignment"}),
    "LFO": frozenset({"Mode", "Type"}),
    "MidiClip": frozenset({"PlaybackMode", "SpanKeyboardMode"}),
    "MultiSampleOsc": frozenset({"WarpMenu", "WarpMenu2"}),
    "NoiseOsc": frozenset({"NoiseType"}),
    "Oscillator": frozenset({"DetuneMode", "LoopMode", "PitchMode", "PitchRatioModMode",
                             "SlicingEnabled", "Type", "UnisonStack"}),
    "RoutingSlot": frozenset({"RoutingDest"}),
    "SampleOsc": frozenset({"WarpMenu", "WarpMenu2"}),
    "SpectralOsc": frozenset({"WarpMenu", "WarpMenu2"}),
    "SubOsc": frozenset({"Shape"}),
    "VoiceFilter": frozenset({"Type"}),
    "WTOsc": frozenset({"PhaseMemory", "WarpMenu", "WarpMenu2"}),
}

# --------------------------------------------------------------------------------------
# delay sync
# --------------------------------------------------------------------------------------

#: synced FXDelay kParamTimeL/R value per division, each read back in the Serum 2.0.23 window
#: (the knob is stepped: 1/8 shows for 0.0325..0.06, 1/4 for 0.07..0.1); 1/8 and 1/4 are the
#: values of the factory Effect Chains
DELAY_SYNC_TIMES = {
    "1/128": 0.002, "1/64": 0.005, "1/32": 0.0125, "1/16": 0.025, "1/8": 0.0387,
    "1/4": 0.0832, "1/2": 0.135, "1/1": 0.25, "2/1": 0.35, "4/1": 0.75,
}
#: kParamOffsetL/R multipliers: Serum shows 1.5 as "Dot", 1.3333 as "Trip", 0.6667 as "Trip 1/2"
DELAY_OFFSET_DOTTED = 1.5
DELAY_OFFSET_TRIPLET = 2.0 / 3.0

# --------------------------------------------------------------------------------------
# FX output level
# --------------------------------------------------------------------------------------

#: kParamLevelOut of a filter or FX module: dB = 40 log10(2 x), so 0.5 = 0 dB, 0.25 = -12 dB,
#: 1.0 = +12 dB (read from the Filter Level display: 0.1 = -28 dB, 0.3 = -8.9 dB, 0.8 = 8.1 dB)
LEVEL_MAX_DB = 40.0 * math.log10(2.0)  # 12.04 dB at 1.0

#: mod source codes not confirmed in the Serum window, labelled from what they modulate in the
#: factory presets (21/22: per-note Fine and Wavetable position, 23: Pan, 38: Master Tuning)
GUESSED_SOURCES = {21: "Note-on Random 1?", 22: "Note-on Random 2?", 23: "Alternate?",
                   38: "Pitch Bend?"}

# --------------------------------------------------------------------------------------
# mod amount in pitch units
# --------------------------------------------------------------------------------------

#: full span in semitones of the pitch destinations: kParamAmount is a % of the span, so
#: Coarse (CoarsePit, -64..+64 st) has 1 st = 100/128 = 0.78125 % (the grid most factory Coarse
#: amounts sit on), Semi (Pitch, -12..+12) 1 st = 4.1667 %, Octave (-4..+4 oct) 1 st = 1.0417 %,
#: Fine (-100..+100 ct) 1 ct = 0.5 %. Master Tuning: span unknown, so no pitch units for it.
PITCH_SPAN_ST: dict[tuple[str, str], float] = {
    ("Oscillator", "CoarsePit"): 128.0,
    ("Oscillator", "Pitch"): 24.0,
    ("Oscillator", "Octave"): 96.0,
    ("Oscillator", "Fine"): 2.0,
}
