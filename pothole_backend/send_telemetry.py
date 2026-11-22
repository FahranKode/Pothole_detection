from supabase import create_client, Client
import os
import threading
import queue

supabase_url = os.environ.get('SUPABASE_URL')
supabase_key = os.environ.get('SUPABASE_KEY')

supabase: Client = create_client(supabase_url, supabase_key)

def antrean(data, maxsize):
    antrean=queue.Queue(maxsize=maxsize)
    

def send_data(pred_data):
    try:
        response = supabase.table('road_damage_events').insert(pred_data).execute()
        print("data terkirim", response.data)

    except Exception as e:
        print("gagal mengirim data: ",e)