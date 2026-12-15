import json,sys
out=sys.argv[1]
def nc(name,track,clr,via=0.6,drill=0.3,prio=0):
    return {"name":name,"clearance":clr,"track_width":track,"via_diameter":via,"via_drill":drill,
            "microvia_diameter":0.3,"microvia_drill":0.1,"diff_pair_width":0.2,"diff_pair_gap":0.25,"diff_pair_via_gap":0.25,
            "wire_width":6,"bus_width":12,"line_style":0,"pcb_color":"rgba(0, 0, 0, 0.000)","schematic_color":"rgba(0, 0, 0, 0.000)","priority":prio}
pro={
 "board":{"design_settings":{
   "defaults":{"copper_line_width":0.2,"copper_text_size_h":1.5,"copper_text_size_v":1.5,"copper_text_thickness":0.3,
               "silk_line_width":0.12,"silk_text_size_h":1.0,"silk_text_size_v":1.0,"silk_text_thickness":0.15},
   "diff_pair_dimensions":[],"drc_exclusions":[],
   "rules":{"min_clearance":0.2,"min_track_width":0.2,"min_via_diameter":0.5,"min_via_annular_width":0.1,
            "min_through_hole_diameter":0.2,"min_hole_clearance":0.25,"min_hole_to_hole":0.25,
            "min_copper_edge_clearance":0.3,"min_silk_clearance":0.0,"min_text_height":0.8,"min_text_thickness":0.08,
            "solder_mask_to_copper_clearance":0.0,"use_height_for_length_calcs":True},
   "track_widths":[0.0,0.3,0.6,1.0,1.5,2.0,2.5,3.0,4.0],"via_dimensions":[{"diameter":0.0,"drill":0.0},{"diameter":0.6,"drill":0.3},{"diameter":0.8,"drill":0.4}]},
  "layer_presets":[],"viewports":[]},
 "boards":[],
 "libraries":{"pinned_footprint_libs":[],"pinned_symbol_libs":[]},
 "meta":{"filename":"PDB_48V_5Rail.kicad_pro","version":3},
 "net_settings":{"classes":[nc("Default",0.3,0.2,prio=2147483647), nc("Power",0.6,0.2,0.8,0.4,0)],
   "meta":{"version":4},
   "netclass_patterns":[{"netclass":"Power","pattern":p} for p in ["+48V","GND","*/SW*","*/VOUT*"]]},
 "pcbnew":{"page_layout_descr_file":""},
 "sheets":[],
 "text_variables":{}
}
json.dump(pro,open(out,"w"),indent=2)
