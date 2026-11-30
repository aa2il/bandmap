#!/usr/bin/env -S uv run --script
#
# OLD: /usr/bin/python3 -u 
#########################################################################################
#
# bandmap.py - Rev. 2.0
# Copyright (C) 2021-6 by Joseph B. Attili, joe DOT aa2il AT gmail DOT com
#
# Simple gui to sort & display dx cluster spots.  Indications as to the age of a spot and
# the "need" status of a spot's DXCC are also given.  The rig can be tuned to a spot by
# clicking on it.
#
# This code needs some libs, e.g. pytz, that may not already be installed.
# Use the package manager to install pip and then from the command line type
# sudo pip install pytz         (or pip3 for python3)
#
# The -u forces unubffered output on stdout making debug easier
#
# This code has three threads:
#   - Main GUI
#   - Cluster Feed
#   - UDP Client
#
# GUI updates from the latter two threads are triggered via a message queue that is polled
# each second by the Main GUI thread.  This avoids a (HUGE!) memory leak that is inherent in 
# Tcl/Tk when using an event_generator.  
#
# TO DO:
#   - There is still a small memory leak but is tolerable
#   - This might be updates to the status message (e.g. scoring) from outside the
#     Main GUI thread - look into this and correct - mechanism is in place, just nees to
#     handler in bm_gui.py->CheckQueue
#   - UDP thread still modifies SPOT WINDOW directly - not called that frequently so haven't
#     addressed this yet
#   - REALLY NEED TO CLEAN UP THIS RAT'S NEST!!!!
#
############################################################################################
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
#########################################################################################

from rig_io import open_rig_connection
from bm_gui import BandMapGUI
from settings import *
from params import *
from dx.cluster_connections import connection,get_logger
from cluster_feed import ClusterFeed
from pprint import pprint
from get_node_list import *
from tcp_server import *
from bm_udp import *
from load_history import load_history
from utilities import check_internet,Memory_Monitor
from watchdog import *
from scoring import Select_Scoring

#########################################################################################

VERSION='2.0'

#########################################################################################

# Begin executable
if __name__ == "__main__":

    print("\n\n***********************************************************************************")
    print("\nStarting Bandmap v"+VERSION+" ...")
    print('\nUse -echo flag to echo lines from zerver')

    # Process command line params
    P=PARAMS()
    print("P=")
    pprint(vars(P))
    print('\n\tPython version=',sys.version_info[0],'.',
          sys.version_info[1],'.',sys.version_info[2],'\n')

    # Memory monitor
    if True:
        if P.SERVER=="WSJT":
            P.MEM = Memory_Monitor('/tmp/BANDMAP_MEMORY_WSJT.TXT')
        else:
            P.MEM = Memory_Monitor('/tmp/BANDMAP_MEMORY.TXT')
    
    # Open connection to rig
    P.sock = open_rig_connection(P.CONNECTION,0,P.PORT,0,'BANDMAP',rig=P.RIG)
    if not P.sock.active:
        print('*** No connection to rig ***')
        #sys,exit(0)

    # Create GUI 
    bm_gui = BandMapGUI(None,P)
    P.bm_gui=bm_gui

    # Read list of nodes - work in progress
    if False:
        get_node_list(P)
        sys.exit(0)

    # Test internet connection
    if P.SERVER!='NONE' and P.SERVER!="WSJT": 
        P.INTERNET,P.host_name,P.host_ip = check_internet()

    # Read various auxilary data files
    P.bm_gui.read_aux_data()
    P.SCORING=Select_Scoring(P)

    # Start thread with UDP server
    if P.BM_UDP_CLIENT:
        P.bm_gui.status_bar.setText('Opening UDP client ...')
        P.udp_server = TCP_Server(P,None,BANDMAP_UDP_PORT,Server=True,
                                  Handler=bm_udp_msg_handler)
        worker = Thread(target=P.udp_server.Listener, args=(),
                        name='Bandmap UDP Server' )
        worker.daemon=True
        worker.start()
        P.threads.append(worker)

        # Enable this do intercept broadcast packets
        #P.udp_bcast_client = UDP_Broadcast_Server(P,None,BROADCAST_UDP_PORT,
        #                                          Server=False)  #,
        #                                              #Handler=UDP_msg_handler)
        
    # Start thread to manage feed from dx cluster
    P.bm_gui.status_bar.setText('Starting Cluster Feed Monitor ...')
    P.ClusterFeed = ClusterFeed(P,200)
        
    # WatchDog - runs in its own thread
    P.WATCHDOG = True
    #P.WATCHDOG = False
    if P.WATCHDOG:
        P.bm_gui.status_bar.setText("Spawning Watchdog ...")
        P.monitor = WatchDog(P,2000)

    # Let's go!
    P.bm_gui.status_bar.setText('And away we go!')
    P.bm_gui.run()
    if False:
        print("P=")
        pprint(vars(P))
        print(' ')
    P.bm_gui.root.mainloop()



