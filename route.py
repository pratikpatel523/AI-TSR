                                                                                                                                           
from flask import Blueprint, request, jsonify, send_file                                                                                   
from werkzeug.utils import secure_filename                                                                                                 
import os                                                                                                                                  
import uuid                                                                                                                                
import tarfile                                                                                                                             
import shutil                                                                                                                              
from datetime import datetime                                                                                                              
                                                                                                                                           
# Blueprint definitions                                                                                                                    
main_bp = Blueprint('main', __name__)                                                                                                      
upload_bp = Blueprint('upload', __name__)                                                                                                  
analysis_bp = Blueprint('analysis', __name__)                                                                                              
                                                                                                                                           
# Allowed file extensions                                                                                                                  
ALLOWED_EXTENSIONS = {'tgz', 'tar.gz', 'zip'}                                                                                              
                                                                                                                                           
def allowed_file(filename):                                                                                                                
    return '.' in filename and \                                                                                                           
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS or \                                                                   
           filename.endswith('.tar.gz')                                                                                                    
                                                                                                                                           
@main_bp.route('/')                                                                                                                        
def index():                                                                                                                               
    return jsonify({                                                                                                                       
        "message": "Network Analysis Tool API",                                                                                            
        "version": "1.0.0",                                                                                                                
        "status": "running"                                                                                                                
    })                                                                                                                                     
                                                                                                                                           
@main_bp.route('/health')                                                                                                                  
def health():                                                                                                                              
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})                                                         
                                                                                                                                           
@upload_bp.route('/upload', methods=['POST'])                                                                                              
def upload_file():                                                                                                                         
    try:                                                                                                                                   
        # Check if file is present                                                                                                         
        if 'file' not in request.files:                                                                                                    
            return jsonify({'error': 'No file provided'}), 400                                                                             
                                                                                                                                           
        file = request.files['file']                                                                                                       
        if file.filename == '':                                                                                                            
            return jsonify({'error': 'No file selected'}), 400                                                                             
                                                                                                                                           
        if file and allowed_file(file.filename):                                                                                           
            # Generate session ID                                                                                                          
            session_id = str(uuid.uuid4())                                                                                                 
                                                                                                                                           
            # Create session directory                                                                                                     
            session_dir = f"/tmp/sessions/{session_id}"                                                                                    
            os.makedirs(session_dir, exist_ok=True)                                                                                        
            os.makedirs(f"{session_dir}/extracted", exist_ok=True)                                                                         
            os.makedirs(f"{session_dir}/results", exist_ok=True)                                                                           
            os.makedirs(f"{session_dir}/reports", exist_ok=True)                                                                           
                                                                                                                                           
            # Save uploaded file                                                                                                           
            filename = secure_filename(file.filename)                                                                                      
            file_path = os.path.join(session_dir, filename)                                                                                
            file.save(file_path)                                                                                                           
                                                                                                                                           
            # Extract file                                                                                                                 
            extraction_result = extract_archive(file_path, f"{session_dir}/extracted")                                                     
                                                                                                                                           
            if extraction_result['success']:                                                                                               
                # Index extracted files                                                                                                    
                indexed_files = index_extracted_files(f"{session_dir}/extracted")                                                          
                                                                                                                                           
                return jsonify({                                                                                                           
                    'session_id': session_id,                                                                                              
                    'filename': filename,                                                                                                  
                    'extracted_files': indexed_files,                                                                                      
                    'status': 'success'                                                                                                    
                }), 200                                                                                                                    
            else:                                                                                                                          
                return jsonify({'error': extraction_result['error']}), 400                                                                 
                                                                                                                                           
        return jsonify({'error': 'Invalid file type'}), 400                                                                                
                                                                                                                                           
    except Exception as e:                                                                                                                 
        return jsonify({'error': str(e)}), 500                                                                                             
                                                                                                                                           
@analysis_bp.route('/analyze/<analysis_type>/<session_id>', methods=['POST'])                                                              
def analyze(analysis_type, session_id):                                                                                                    
    try:                                                                                                                                   
        session_dir = f"/tmp/sessions/{session_id}"                                                                                        
        if not os.path.exists(session_dir):                                                                                                
            return jsonify({'error': 'Session not found'}), 404                                                                            
                                                                                                                                           
        # Route to appropriate analysis based on type                                                                                      
        analysis_functions = {                                                                                                             
            'system': analyze_system_logs,                                                                                                 
            'performance': analyze_performance,                                                                                            
            'security': analyze_security,                                                                                                  
            'connectivity': analyze_connectivity,                                                                                          
            'general': analyze_general                                                                                                     
        }                                                                                                                                  
                                                                                                                                           
        if analysis_type not in analysis_functions:                                                                                        
            return jsonify({'error': 'Invalid analysis type'}), 400                                                                        
                                                                                                                                           
        result = analysis_functions[analysis_type](session_dir)                                                                            
        return jsonify(result)                                                                                                             
                                                                                                                                           
    except Exception as e:                                                                                                                 
        return jsonify({'error': str(e)}), 500                                                                                             
                                                                                                                                           
@analysis_bp.route('/download/<session_id>/<report_type>')                                                                                 
def download_report(session_id, report_type):                                                                                              
    try:                                                                                                                                   
        report_path = f"/tmp/sessions/{session_id}/reports/{report_type}.xlsx"                                                             
        if os.path.exists(report_path):                                                                                                    
            return send_file(report_path, as_attachment=True)                                                                              
        else:                                                                                                                              
            return jsonify({'error': 'Report not found'}), 404                                                                             
    except Exception as e:                                                                                                                 
        return jsonify({'error': str(e)}), 500                                                                                             
                                                                                                                                           
def extract_archive(file_path, extract_to):                                                                                                
    try:                                                                                                                                   
        if file_path.endswith('.tgz') or file_path.endswith('.tar.gz'):                                                                    
            with tarfile.open(file_path, 'r:gz') as tar:                                                                                   
                tar.extractall(path=extract_to)                                                                                            
        elif file_path.endswith('.zip'):                                                                                                   
            import zipfile                                                                                                                 
            with zipfile.ZipFile(file_path, 'r') as zip_ref:                                                                               
                zip_ref.extractall(extract_to)                                                                                             
                                                                                                                                           
        return {'success': True}                                                                                                           
    except Exception as e:                                                                                                                 
        return {'success': False, 'error': str(e)}                                                                                         
                                                                                                                                           
def index_extracted_files(extract_dir):                                                                                                    
    indexed_files = {                                                                                                                      
        'system_logs': [],                                                                                                                 
        'performance_files': [],                                                                                                           
        'security_logs': [],                                                                                                               
        'connectivity_files': [],                                                                                                          
        'general_files': [],                                                                                                               
        'other_files': []                                                                                                                  
    }                                                                                                                                      
                                                                                                                                           
    for root, dirs, files in os.walk(extract_dir):                                                                                         
        for file in files:                                                                                                                 
            file_path = os.path.join(root, file)                                                                                           
            relative_path = os.path.relpath(file_path, extract_dir)                                                                        
                                                                                                                                           
            # Categorize files based on patterns from roadmap                                                                              
            if 'system.log' in file.lower():                                                                                               
                indexed_files['system_logs'].append(relative_path)                                                                         
            elif file.endswith('.rrd'):                                                                                                    
                indexed_files['performance_files'].append(relative_path)                                                                   
            elif 'ips' in file.lower() or 'reputation' in file.lower():                                                                    
                indexed_files['security_logs'].append(relative_path)                                                                       
            elif 'general.txt' in file.lower():                                                                                            
                indexed_files['general_files'].append(relative_path)                                                                       
            elif 'statistics.txt' in file.lower():                                                                                         
                indexed_files['performance_files'].append(relative_path)                                                                   
            else:                                                                                                                          
                indexed_files['other_files'].append(relative_path)                                                                         
                                                                                                                                           
    return indexed_files                                                                                                                   
                                                                                                                                           
# Analysis Functions - Integrated with existing Python scripts                                                                                  
                                                                                                                                                
def analyze_system_logs(session_dir):                                                                                                           
    """Analyze system logs using system_final.py logic"""                                                                                       
    try:                                                                                                                                        
        import subprocess                                                                                                                       
        import glob                                                                                                                             
                                                                                                                                                
        # Find system.log files in extracted directory                                                                                          
        system_log_files = glob.glob(f"{session_dir}/extracted/**/system.log", recursive=True)                                                  
                                                                                                                                                
        if not system_log_files:                                                                                                                
            return {'status': 'warning', 'message': 'No system.log files found', 'data': {}}                                                    
                                                                                                                                                
        results = []                                                                                                                            
        for log_file in system_log_files:                                                                                                       
            # Use the system_final.py logic (simplified for API)                                                                                
            result = run_system_analysis(log_file, session_dir)                                                                                 
            results.append(result)                                                                                                              
                                                                                                                                                
        return {                                                                                                                                
            'status': 'completed',                                                                                                              
            'message': f'System log analysis completed for {len(results)} files',                                                               
            'data': {                                                                                                                           
                'files_analyzed': len(results),                                                                                                 
                'results': results,                                                                                                             
                'csv_reports': f"{session_dir}/reports/system_analysis.csv"                                                                     
            }                                                                                                                                   
        }                                                                                                                                       
    except Exception as e:                                                                                                                      
        return {'status': 'error', 'message': f'System analysis failed: {str(e)}', 'data': {}}                                                  
                                                                                                                                                
def analyze_performance(session_dir):                                                                                                           
    """Analyze performance data using RRD and statistics files"""                                                                               
    try:                                                                                                                                        
        import glob                                                                                                                             
                                                                                                                                                
        # Find RRD and statistics files                                                                                                         
        rrd_files = glob.glob(f"{session_dir}/extracted/**/*.rrd", recursive=True)                                                              
        stats_files = glob.glob(f"{session_dir}/extracted/**/statistics.txt", recursive=True)                                                   
                                                                                                                                                
        results = {                                                                                                                             
            'rrd_files': len(rrd_files),                                                                                                        
            'stats_files': len(stats_files),                                                                                                    
            'graphs_generated': 0,                                                                                                              
            'reports': []                                                                                                                       
        }                                                                                                                                       
                                                                                                                                                
        # Process RRD files                                                                                                                     
        for rrd_file in rrd_files:                                                                                                              
            graph_result = process_rrd_file(rrd_file, session_dir)                                                                              
            if graph_result:                                                                                                                    
                results['graphs_generated'] += 1                                                                                                
                results['reports'].append(graph_result)                                                                                         
                                                                                                                                                
        # Process statistics files                                                                                                              
        for stats_file in stats_files:                                                                                                          
            stats_result = process_statistics_file(stats_file, session_dir)                                                                     
            if stats_result:                                                                                                                    
                results['reports'].append(stats_result)                                                                                         
                                                                                                                                                
        return {                                                                                                                                
            'status': 'completed',                                                                                                              
            'message': f'Performance analysis completed - {results["graphs_generated"]} graphs generated',                                      
            'data': results                                                                                                                     
        }                                                                                                                                       
    except Exception as e:                                                                                                                      
        return {'status': 'error', 'message': f'Performance analysis failed: {str(e)}', 'data': {}}                                             
                                                                                                                                                
def analyze_security(session_dir):                                                                                                              
    """Analyze security logs using inspection_latest_2509.py logic"""                                                                           
    try:                                                                                                                                        
        import glob                                                                                                                             
                                                                                                                                                
        # Find security log files                                                                                                               
        security_patterns = ['**/ipsAlert.log', '**/ipsBlock.log', '**/reputationAlert.log', '**/reputationBlock.log']                          
        security_files = []                                                                                                                     
                                                                                                                                                
        for pattern in security_patterns:                                                                                                       
            files = glob.glob(f"{session_dir}/extracted/{pattern}", recursive=True)                                                             
            security_files.extend(files)                                                                                                        
                                                                                                                                                
        if not security_files:                                                                                                                  
            return {'status': 'warning', 'message': 'No security log files found', 'data': {}}                                                  
                                                                                                                                                
        results = []                                                                                                                            
        for log_file in security_files:                                                                                                         
            result = process_security_log(log_file, session_dir)                                                                                
            results.append(result)                                                                                                              
                                                                                                                                                
        return {                                                                                                                                
            'status': 'completed',                                                                                                              
            'message': f'Security analysis completed for {len(results)} files',                                                                 
            'data': {                                                                                                                           
                'files_analyzed': len(results),                                                                                                 
                'results': results,                                                                                                             
                'high_severity_alerts': sum(r.get('high_severity', 0) for r in results),                                                        
                'blocked_ips': sum(r.get('blocked_ips', 0) for r in results)                                                                    
            }                                                                                                                                   
        }                                                                                                                                       
    except Exception as e:                                                                                                                      
        return {'status': 'error', 'message': f'Security analysis failed: {str(e)}', 'data': {}}                                                
                                                                                                                                                
def analyze_connectivity(session_dir):                                                                                                          
    """Analyze connectivity issues using network analysis scripts"""                                                                            
    try:                                                                                                                                        
        import glob                                                                                                                             
                                                                                                                                                
        # Find network-related files                                                                                                            
        network_files = glob.glob(f"{session_dir}/extracted/**/network*", recursive=True)                                                       
        connection_files = glob.glob(f"{session_dir}/extracted/**/connection*", recursive=True)                                                 
                                                                                                                                                
        all_files = network_files + connection_files                                                                                            
                                                                                                                                                
        if not all_files:                                                                                                                       
            return {'status': 'warning', 'message': 'No connectivity files found', 'data': {}}                                                  
                                                                                                                                                
        results = []                                                                                                                            
        for file_path in all_files:                                                                                                             
            result = process_connectivity_file(file_path, session_dir)                                                                          
            results.append(result)                                                                                                              
                                                                                                                                                
        return {                                                                                                                                
            'status': 'completed',                                                                                                              
            'message': f'Connectivity analysis completed for {len(results)} files',                                                             
            'data': {                                                                                                                           
                'files_analyzed': len(results),                                                                                                 
                'results': results                                                                                                              
            }                                                                                                                                   
        }                                                                                                                                       
    except Exception as e:                                                                                                                      
        return {'status': 'error', 'message': f'Connectivity analysis failed: {str(e)}', 'data': {}}                                            
                                                                                                                                                
def analyze_general(session_dir):                                                                                                               
    """Analyze general configuration using gen_update.py logic"""                                                                               
    try:                                                                                                                                        
        import glob                                                                                                                             
                                                                                                                                                
        # Find general.txt and configuration files                                                                                              
        general_files = glob.glob(f"{session_dir}/extracted/**/general.txt", recursive=True)                                                    
        config_files = glob.glob(f"{session_dir}/extracted/**/*.conf", recursive=True)                                                          
                                                                                                                                                
        all_files = general_files + config_files                                                                                                
                                                                                                                                                
        if not all_files:                                                                                                                       
            return {'status': 'warning', 'message': 'No general configuration files found', 'data': {}}                                         
                                                                                                                                                
        results = []                                                                                                                            
        for file_path in all_files:                                                                                                             
            result = process_general_file(file_path, session_dir)                                                                               
            results.append(result)                                                                                                              
                                                                                                                                                
        return {                                                                                                                                
            'status': 'completed',                                                                                                              
            'message': f'General analysis completed for {len(results)} files',                                                                  
            'data': {                                                                                                                           
                'files_analyzed': len(results),                                                                                                 
                'results': results                                                                                                              
            }                                                                                                                                   
        }                                                                                                                                       
    except Exception as e:                                                                                                                      
        return {'status': 'error', 'message': f'General analysis failed: {str(e)}', 'data': {}}                                                 
                                                                                                                                                
# Helper functions for script integration                                                                                                       
                                                                                                                                                
def run_system_analysis(log_file, session_dir):                                                                                                 
    """Run system log analysis based on system_final.py"""                                                                                      
    # This would contain the core logic from system_final.py                                                                                    
    # Simplified version for now                                                                                                                
    return {                                                                                                                                    
        'file': os.path.basename(log_file),                                                                                                     
        'status': 'analyzed',                                                                                                                   
        'csv_output': f"{session_dir}/reports/system_{os.path.basename(log_file)}.csv"                                                          
    }                                                                                                                                           
                                                                                                                                                
def process_rrd_file(rrd_file, session_dir):                                                                                                    
    """Process RRD file to generate graphs"""                                                                                                   
    # This would use rrd.py logic to generate graphs                                                                                            
    return {                                                                                                                                    
        'file': os.path.basename(rrd_file),                                                                                                     
        'graphs': f"{session_dir}/reports/graph_{os.path.basename(rrd_file)}.png"                                                               
    }                                                                                                                                           
                                                                                                                                                
def process_statistics_file(stats_file, session_dir):                                                                                           
    """Process statistics file"""                                                                                                               
    return {                                                                                                                                    
        'file': os.path.basename(stats_file),                                                                                                   
        'analysis': f"{session_dir}/reports/stats_{os.path.basename(stats_file)}.csv"                                                           
    }                                                                                                                                           
                                                                                                                                                
def process_security_log(log_file, session_dir):                                                                                                
    """Process security log using inspection logic"""                                                                                           
    return {                                                                                                                                    
        'file': os.path.basename(log_file),                                                                                                     
        'high_severity': 0,  # Would count from actual analysis                                                                                 
        'blocked_ips': 0,    # Would count from actual analysis                                                                                 
        'csv_output': f"{session_dir}/reports/security_{os.path.basename(log_file)}.csv"                                                        
    }                                                                                                                                           
                                                                                                                                                
def process_connectivity_file(file_path, session_dir):                                                                                          
    """Process connectivity-related files"""                                                                                                    
    return {                                                                                                                                    
        'file': os.path.basename(file_path),                                                                                                    
        'analysis': f"{session_dir}/reports/connectivity_{os.path.basename(file_path)}.txt"                                                     
    }                                                                                                                                           
                                                                                                                                                
def process_general_file(file_path, session_dir):                                                                                               
    """Process general configuration files"""                                                                                                   
    return {                                                                                                                                    
        'file': os.path.basename(file_path),                                                                                                    
        'analysis': f"{session_dir}/reports/general_{os.path.basename(file_path)}.txt"                                                          
    }  