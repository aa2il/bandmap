#########################################################################################
#
# udp.py - Rev. 1.0
# Copyright (C) 2021-6 by Joseph B. Attili, joe DOT aa2il AT gmail DOT com
#
# UDP messaging for bandmap.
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

import sys
from pprint import pprint
import zlib
from utilities import freq2band
from datetime import datetime
from collections import OrderedDict
import pytz

#########################################################################################

# UDP Message handler for bandmap
def bm_udp_msg_handler(self,sock,msg):
    id=sock.getpeername()
    print('BM UDP MSG HANDLER: id=',id,'\tmsg=',msg.rstrip())
    P=self.P

    if False:
        print("P=")
        pprint(vars(P))
        print(' ')
    
    msgs=msg.split('\n')
    for m in msgs:
        mm=m.split(':')
        print('BM UDP MSG HANDLER: m=',m,'\tmm[0]=',mm[0])

        if mm[0]=='Name':
            
            # Name:Client_name
            if mm[1]=='?':
                print('BM UDP MSG HANDLER: Server name query')
                msg2='Name:BANDMAP\n'
                sock.send(msg2.encode())
            else:
                print('BM UDP MSG HANDLER: Server name is',mm[1])
            return
                
        elif mm[0]=='RunFreq' and mm[1] in ['UP','DOWN']:

            # Do nothing - this is too slow so its handled in the SDR for now
            print('BM UDP MSG HANDLER: RunFreq - Move along, Nothing to see here')
            return

            # Sift through spots an find a gap to run in
            frq=float(mm[2])
            band = freq2band(1e-3*frq)
            print('BM UDP MSG HANDLER: RunFreq - frq=',frq,'\tband=',band)
            spots = P.bm_gui.collect_spots(band,not mm[1]=='UP',OVERRIDE=True)
            print('\tspots=',spots)

            flast=None
            MIN_DF=1e-3*500
            for x in spots:
                f  = x.frequency
                if not flast:
                    flast = f
                df = abs( f - flast )
                print('\t',x.dx_call,'\t',flast,'\t',f,'\t',df)
                if df>MIN_DF:
                    if (mm[1]=='UP' and flast>frq and f>frq) or \
                       (mm[1]=='DOWN' and flast<frq and f<frq):
                        frq2=0.5*(f+flast)
                        msg='RunFreq:TRY:'+str(frq2)
                        print('BM UDP MSG HANDLER: RunFreq - Suggested freq=',frq2,
                              '\nSending msg=',msg)
                        #P.udp_server.Broadcast(msg)
                        sock.send(msg.encode())
                        return
                flast = f
            print('BM UDP MSG HANDLER: RunFreq - Unable to suggest a freq')
            return
                
        elif mm[0] in ['SPOT','POST']:

            # SPOT:CALL:FREQ:MODE
            print('\nBM UDP MSG HANDLER: Received SPOT:',mm)
            call=mm[1]
            freq=round( float(mm[2]) , 1)
            mode=mm[3]
            print('\t',call,freq,mode)
            if mm[0]=='SPOT':
                UTC = pytz.utc
                now = datetime.utcnow().replace(tzinfo=UTC)
                line = 'DX de %-9s %8.1f  %-12s %-30s %4sZ' % \
                    ('AA2IL'+'-#:',freq,call,mode+' 0 dB',
                     now.strftime("%H%M") )
                print(line)
                P.ClusterFeed.digest_spot(line)
            else:
                P.bm_gui.SpotWin.FillBoxes(call,freq,'')
                
            return
     
        elif mm[0]=='LOG':

            # LOG:CALL:BAND:FREQ:MODE:DATE_OFF:TIME_OFF:QTH
            print('\nUDP: Received LOGged contact:',mm)
            qso = OrderedDict()
            qso['call']         = mm[1]
            qso['band']         = mm[2]
            #qso['freq']         = mm[3]
            qso['mode']         = mm[4]
            qso['qso_date_off'] = mm[5]
            qso['time_off']     = mm[6]
            qso['qth']          = mm[7]
            P.qsos.append(qso)
            print('\tUDP LOG: qso=',qso)
            P.SCORING.otf_scoring(qso)
            P.ClusterFeed.lb_update()

            # Grab lock
            lock=P.ClusterFeed.lock
            lock_to=P.ClusterFeed.lock_to
            acq=lock.acquire(timeout=lock_to)
            if not acq:
                print('BM UDP MSG HANDLER: Unable to acquire lock - giving up!')
                return
 
            # Check if this entry is currently being displayed
            b = int( qso['band'].split("m")[0] )
            idx = [i for i,x in enumerate(P.current) if x.dx_call == qso['call'] and x.band==b]
            print('\tb=',b,'\tidx=',idx)
            if len(idx)>0:
                #P.idx=idx[0]
                #P.color='red'
                #print('BM UDP MSG HANDLER: Generating CONFIG event ...')
                #P.bm_gui.root.event_generate("<<configEntry>>",
                #                             when="tail",
                #                             state=3)
                #print('BM UDP MSG HANDLER: Done with CONFIG event')
                P.bm_gui.update_queue.put( ['Config',idx[0],'red'] )
                
            """                
            else:
                #print('\tP.current=',P.current)
                for x in P.current:
                    print(x,x.dx_call,x.band)
            """
                
            lock.release()
            
            return
            
        elif mm[0]=='SpotList':
            
            if mm[1]=='Refresh':
                print('BM UDP MSG HANDLER: Received SpotList Refresh')
                return
            elif mm[1]=='?':
                band=P.GUI_BAND
            else:
                band=mm[1]
            
            if mm[1]=='?' or mm[2]=='?':
                spot_list_query(P,sock,band)
                
            return
                    
        print('UDP MSG HANDLER: Not sure what to do with this',mm)
     


def spot_list_query(P,sock=None,band=None):
    
    print('BM UDP SPOTLIST QUERY: band=',band)
    if not hasattr(P,'gui') and False:
        print('BM UDP SPOTLIST QUERY: No Gui?')
        return

    if not band:
        band=P.GUI_BAND
        print('\tband=',band)
    
    a=[]
    spots = P.bm_gui.collect_spots(band,OVERRIDE=True)
    for x in spots:
        color=x.color
        if color=='lightgreen':
            #continue
            color='lg'
        elif color=='yellow':
            color='y'
        elif color=='red':
            color='r'
        elif color=='coral':
            color='c'
        a.append(x.dx_call)
        a.append(x.frequency)
        try:
            a.append(color)
        except:
            match = P.ClusterFeed.B4(x,band)
            c,c2,age=P.ClusterFeed.spot_color(match,x)
            a.append(c2)
    a=str(a)
    msg2='SpotList:'+band+':'+a+'\n'
    #print('\nReply:',msg2)

    if len(msg2)>1000:
        # Compress text
        msg22 = zlib.compress(msg2.encode())
        
        # Check size of text b4 and after compression
        if True:
            a_size=sys.getsizeof(msg2)
            print('msg2=',msg2,'\nSize of original msg',a_size)
            a2_size=sys.getsizeof(msg22)
            print("Size of compressed msg:",a2_size)

        # Decompressing text
        #a3=zlib.decompress(msg22)
            
        #Check size of text after decompression
        #a3_size=sys.getsizeof(a3)
        #print("Size of decompressed text",a3_size,'\na3=',a3)
        #print("\nDifference of size= ", a_size-a2_size)

        print('BM UDP SPOTLIST QUERY: Sending compressed message ...')
        if sock:
            sock.send(msg22)
        else:
            P.udp_server.Broadcast(msg22)
        
    else:
        
        print('BM UDP SPOTLIST QUERY: Sending message ...')
        if sock:
            sock.send(msg2.encode())
        else:
            P.udp_server.Broadcast(msg2)
                    
    print('BM UDP SPOTLIST QUERY: Done.')
        
